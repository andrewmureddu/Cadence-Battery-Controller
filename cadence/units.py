"""Unit models. A unit model must provide:

    capacity        energy capacity (kWh) or equivalent
    soc             state of charge / fill level in [0, 1]
    limits()        -> (max_discharge_kW, max_charge_kW) right now
    step(u, dt)     apply terminal power u (kW, + = deliver), advance state
    damage(k)       fraction of life consumed so far (1.0 = end of life)

BatteryUnit is a napkin-level battery module: energy balance with losses,
a first-order thermal model, and a semi-empirical wear model with three
terms (cycle depth via rainflow, C-rate stress, calendar), all scaled by an
Arrhenius-style temperature factor. Parameters are LFP-like defaults, not
fitted to any specific cell.
"""

import math


def rainflow(points):
    """Rainflow-count a sequence of turning points. Returns [(range, count)]."""
    stack, cycles = [], []
    for p in points:
        stack.append(p)
        while len(stack) >= 3:
            x = abs(stack[-1] - stack[-2])
            y = abs(stack[-2] - stack[-3])
            if x < y:
                break
            if len(stack) == 3:
                cycles.append((y, 0.5))
                stack.pop(0)
            else:
                last = stack.pop()
                stack.pop()
                stack.pop()
                stack.append(last)
                cycles.append((y, 1.0))
    for i in range(len(stack) - 1):
        cycles.append((abs(stack[i + 1] - stack[i]), 0.5))
    return cycles


class BatteryUnit:
    def __init__(
        self,
        name,
        capacity_kwh=70.0,
        p_max_kw=140.0,
        soc=0.5,
        soc_min=0.05,
        soc_max=0.95,
        # losses
        conv_fixed_kw=0.15,      # converter/BMS overhead while active
        conv_lin=0.01,           # proportional converter loss
        r_cell=0.02,             # cell I2R loss = r_cell * u^2 / p_max (2% at p_max)
        # thermal
        t_amb=25.0,
        c_th_kj_per_k=450.0,
        r_th_k_per_kw=5.0,
        # wear
        cycles_to_eol=5000.0,    # full 100%-DoD cycles to end of life at 25 C
        crate_gamma=0.10,        # extra wear per EFC = gamma * C-rate^2
        calendar_years=20.0,     # years to end of life at rest, 25 C, 50% SoC
        cal_soc_alpha=1.0,       # calendar factor exp(alpha * (soc - 0.5))
        arrhenius_doubling_k=15.0,
        aging_mult=1.0,          # manufacturing spread on wear rate
        tp_hysteresis=1e-4,      # SoC turning-point hysteresis for rainflow
    ):
        self.name = name
        self.capacity = capacity_kwh
        self.p_max = p_max_kw
        self.soc = soc
        self.soc_min, self.soc_max = soc_min, soc_max
        self.conv_fixed, self.conv_lin, self.r_cell = conv_fixed_kw, conv_lin, r_cell
        self.t_amb, self.temp = t_amb, t_amb
        self.c_th, self.r_th = c_th_kj_per_k, r_th_k_per_kw
        self.n100, self.gamma = cycles_to_eol, crate_gamma
        self.cal_years, self.cal_alpha = calendar_years, cal_soc_alpha
        self.arr_k = arrhenius_doubling_k
        self.mult = aging_mult
        self.hyst = tp_hysteresis

        # accumulators
        self.loss_kwh = 0.0
        self.throughput_kwh = 0.0
        self.d_crate = 0.0
        self.d_cal = 0.0
        self.temp_max = t_amb
        self._tp = [soc]          # SoC turning points
        self._dir = 0
        self._arr_w = 0.0
        self._arr_wsum = 0.0

    # ---- limits ---------------------------------------------------------
    def limits(self, dt):
        """Max discharge and charge power (kW, both >= 0) for the next step."""
        h = dt / 3600.0
        e_out = max(0.0, (self.soc - self.soc_min) * self.capacity) / h
        e_in = max(0.0, (self.soc_max - self.soc) * self.capacity) / h
        return min(self.p_max, e_out * 0.95), min(self.p_max, e_in * 0.95)

    # ---- dynamics -------------------------------------------------------
    def _arrhenius(self):
        return 2.0 ** ((self.temp - 25.0) / self.arr_k)

    def step(self, u, dt):
        h = dt / 3600.0
        active = abs(u) > 1e-6
        cell_heat = self.r_cell * u * u / self.p_max
        conv = (self.conv_fixed + self.conv_lin * abs(u)) if active else 0.0
        loss = cell_heat + conv
        # cell-side power: losses always drain the cell
        p_cell = u + loss
        self.soc -= p_cell * h / self.capacity
        self.loss_kwh += loss * h
        self.throughput_kwh += abs(u) * h

        # thermal: only cell I2R heats the module
        dT = (cell_heat - (self.temp - self.t_amb) / self.r_th) * dt / self.c_th
        self.temp += dT
        self.temp_max = max(self.temp_max, self.temp)
        arr = self._arrhenius()

        # C-rate stress: gamma * c^2 per equivalent full cycle of throughput
        c = abs(u) / self.capacity
        efc = abs(p_cell) * h / (2.0 * self.capacity)
        self.d_crate += self.mult * arr * self.gamma * c * c * efc / self.n100

        # calendar
        cal_rate = math.exp(self.cal_alpha * (self.soc - 0.5)) / (self.cal_years * 8760.0)
        self.d_cal += self.mult * arr * cal_rate * h

        # throughput-weighted temperature factor for cycle wear
        self._arr_w += arr * abs(p_cell)
        self._arr_wsum += abs(p_cell)

        # SoC turning points for rainflow (with hysteresis)
        tp, x = self._tp, self.soc
        if self._dir == 0:
            if x - tp[-1] > self.hyst:
                self._dir = 1
                tp.append(x)
            elif tp[-1] - x > self.hyst:
                self._dir = -1
                tp.append(x)
        elif self._dir > 0:
            if x > tp[-1]:
                tp[-1] = x
            elif tp[-1] - x > self.hyst:
                tp.append(x)
                self._dir = -1
        else:
            if x < tp[-1]:
                tp[-1] = x
            elif x - tp[-1] > self.hyst:
                tp.append(x)
                self._dir = 1

    # ---- wear -----------------------------------------------------------
    def d_cycle(self, k=1.3):
        """Cycle-depth damage: sum over rainflow cycles of DoD^k / N100."""
        arr = self._arr_w / self._arr_wsum if self._arr_wsum > 0 else 1.0
        total = sum(cnt * rng ** k for rng, cnt in rainflow(self._tp))
        return self.mult * arr * total / self.n100

    def damage(self, k=1.3):
        return self.d_cycle(k) + self.d_crate + self.d_cal

    def efc(self):
        return self.throughput_kwh / (2.0 * self.capacity)
