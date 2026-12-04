"""Dispatch policies: how a pool-level demand is split across units.

Share           every unit carries its capacity-weighted share of everything
                (a conventional parallel pack; the baseline to beat).
RolePolicy      units hold roles (anchor / mediator / sprinter); each role
                carries one band of the demand. Three modes:
                  fixed  - roles never change
                  ring   - roles rotate around the pool on a fixed cadence
                           (sprinters become anchors, anchors must sprint)
                  steer  - at each cadence step, roles are reassigned by
                           measured health: the hardest role goes to the
                           unit with the most life left
                `soft` (0..1) blends the role dispatch with pure sharing:
                0 = Share, 1 = hard roles.
"""

import math

from . import ROLES
from .bands import ThreeBandSplitter


def _split_by_capacity(power, members, units):
    cap = sum(units[i].capacity for i in members)
    return {i: power * units[i].capacity / cap for i in members}


class Share:
    """Every unit carries a share of everything.

    steer=False: capacity-weighted shares (a conventional parallel pack).
    steer=True:  every `every_s`, re-weight shares by each unit's measured
                 load-driven wear per kWh moved: units that wear faster
                 carry less. Weight = capacity * (mean_rate / rate)^beta.
    """

    def __init__(self, units, dt, steer=False, every_s=2 * 3600, beta=1.0,
                 wear_k=1.3, **_):
        self.units, self.dt = units, dt
        self.steer, self.every, self.beta, self.wear_k = steer, every_s, beta, wear_k
        self.name = "share, steered" if steer else "share"
        self.weights = [u.capacity for u in units]
        self.next_update = every_s
        self._last = [(0.0, 0.0)] * len(units)

    def roles(self):
        return ["shared"] * len(self.units)

    def _update(self):
        rates = []
        for i, u in enumerate(self.units):
            d = u.d_cycle(self.wear_k) + u.d_crate
            th = u.throughput_kwh
            d0, th0 = self._last[i]
            self._last[i] = (d, th)
            rates.append((d - d0) / (th - th0) if th > th0 else None)
        known = [r for r in rates if r]
        if not known:
            return
        mean = sum(known) / len(known)
        self.weights = [u.capacity * ((mean / r) ** self.beta if r else 1.0)
                        for u, r in zip(self.units, rates)]

    def dispatch(self, t, p):
        if self.steer and t >= self.next_update:
            self._update()
            self.next_update += self.every
        total = sum(self.weights)
        return [p * w / total for w in self.weights]


def size_roles(demand, dt, n_units, unit_kwh, unit_kw, tau_fast=10.0,
               tau_slow=300.0, usable=0.6, k_pool_per_h=0.5):
    """Derive role counts from the demand instead of fixing them.

    For each band: units needed for energy = (range of the band's
    integrated energy) / (usable kWh per unit); units needed for power =
    peak band power / unit power. Each role gets at least that many (and
    at least one); leftover units go to the roles in proportion to need.
    """
    sp = ThreeBandSplitter(tau_fast, tau_slow, dt)
    e = [0.0, 0.0, 0.0]
    lo = [0.0, 0.0, 0.0]
    hi = [0.0, 0.0, 0.0]
    peak = [0.0, 0.0, 0.0]
    for p in demand:
        for j, b in enumerate(sp.step(p)):
            if j == 0:
                b -= k_pool_per_h * e[0]   # pool SoC correction acts on the slow band
            e[j] += b * dt / 3600.0
            lo[j], hi[j] = min(lo[j], e[j]), max(hi[j], e[j])
            peak[j] = max(peak[j], abs(b))
    need = [max(1.0, (hi[j] - lo[j]) / (usable * unit_kwh), peak[j] / unit_kw)
            for j in range(3)]
    feasible = sum(math.ceil(x) for x in need) <= n_units
    if feasible:
        counts = [math.ceil(x) for x in need]
        while sum(counts) < n_units:
            j = max(range(3), key=lambda j: need[j] / counts[j])
            counts[j] += 1
    else:
        # not enough units to give every role what it needs: scale down in
        # proportion to need (each role keeps at least one unit)
        counts = [max(1, int(n_units * x / sum(need))) for x in need]
        while sum(counts) < n_units:
            j = max(range(3), key=lambda j: need[j] / counts[j])
            counts[j] += 1
    return tuple(counts), need, feasible


class RolePolicy:
    def __init__(self, units, dt, counts=(5, 5, 5), mode="ring",
                 tau_fast=10.0, tau_slow=300.0, rotate_every_s=4 * 3600,
                 k_align_per_h=2.0, soc_target=0.5, wear_k=1.3, soft=1.0,
                 initial=None, groups=None):
        if sum(counts) != len(units):
            raise ValueError("role counts must sum to the number of units")
        if counts[0] < 1:
            raise ValueError("need at least one anchor")
        if mode not in ("fixed", "ring", "steer"):
            raise ValueError(mode)
        self.units, self.dt, self.mode = units, dt, mode
        self.counts = counts
        self.soft = soft   # 0 = pure sharing, 1 = hard roles
        self.name = f"{mode} {counts[0]}-{counts[1]}-{counts[2]}"
        self.split = ThreeBandSplitter(tau_fast, tau_slow, dt)
        self.rotate_every = rotate_every_s
        self.k_align = k_align_per_h
        self.target = soc_target
        self.wear_k = wear_k
        # role ring: unit i holds ring[(i + offset) % N]
        self.ring = [r for r, n in zip(ROLES, counts) for _ in range(n)]
        self.assign = list(initial) if initial else list(self.ring)
        # groups: a class label per unit; if given, ring rotation stays inside
        # each class (e.g. LFP units rotate among themselves)
        self.groups = groups
        self.offset = 0
        self.next_rotation = rotate_every_s
        self._last_damage = [0.0] * len(units)
        self.role_wear = {r: [] for r in ROLES}   # observed wear rate per epoch
        self.epochs = 0

    def roles(self):
        return list(self.assign)

    # ---- cadence ----------------------------------------------------------
    def _rotate(self):
        n = len(self.units)
        dmg = [u.damage(self.wear_k) for u in self.units]
        # record observed wear per role this epoch
        for i, r in enumerate(self.assign):
            self.role_wear[r].append(dmg[i] - self._last_damage[i])
        self._last_damage = dmg
        self.epochs += 1
        if self.mode == "fixed":
            return
        if self.mode == "ring" and self.groups:
            for g in sorted(set(self.groups)):
                idx = [i for i in range(n) if self.groups[i] == g]
                roles = [self.assign[i] for i in idx]
                roles = roles[-1:] + roles[:-1]
                for i, r in zip(idx, roles):
                    self.assign[i] = r
            return
        if self.mode == "ring" and self.assign != [self.ring[(i + self.offset) % n] for i in range(n)]:
            # custom initial assignment: rotate it as a ring
            self.assign = self.assign[-1:] + self.assign[:-1]
            return
        if self.mode == "ring":
            self.offset = (self.offset + 1) % n
            self.assign = [self.ring[(i + self.offset) % n] for i in range(n)]
            return
        # steer: rank roles by observed wear rate per unit (hardest first),
        # rank units by health (most life left first), deal out.
        def rate(r):
            w = self.role_wear[r]
            return sum(w) / len(w) if w else 0.0
        hardest_first = sorted(ROLES, key=rate, reverse=True)
        new = list(self.assign)
        for g in (sorted(set(self.groups)) if self.groups else [None]):
            idx = [i for i in range(n) if not self.groups or self.groups[i] == g]
            slots = sorted((self.assign[i] for i in idx), key=hardest_first.index)
            for i, r in zip(sorted(idx, key=lambda i: dmg[i]), slots):
                new[i] = r
        self.assign = new

    # ---- dispatch ---------------------------------------------------------
    def dispatch(self, t, p):
        if t >= self.next_rotation:
            self._rotate()
            self.next_rotation += self.rotate_every
        slow, mid, fast = self.split.step(p)
        units = self.units
        members = {r: [i for i, a in enumerate(self.assign) if a == r] for r in ROLES}
        u = [0.0] * len(units)
        # an empty role hands its band to the next slower role
        carry = 0.0
        for r, band in zip(reversed(ROLES), (fast, mid, slow)):
            if not members[r]:
                carry += band
                continue
            for i, v in _split_by_capacity(band + carry, members[r], units).items():
                u[i] += v
            carry = 0.0
        # alignment: sprinters re-centre against mediators,
        # mediators re-centre against anchors (zero-sum inside the pool);
        # with no mediators, sprinters re-centre against anchors directly
        med = "mediator" if members["mediator"] else "anchor"
        for src, sink in (("sprinter", med), ("mediator", "anchor")):
            if not members[src]:
                continue
            moved = 0.0
            for i in members[src]:
                a = self.k_align * units[i].capacity * (units[i].soc - self.target)
                u[i] += a
                moved += a
            for i, v in _split_by_capacity(-moved, members[sink], units).items():
                u[i] += v
        if self.soft >= 1.0:
            return u
        lam = self.soft
        share = _split_by_capacity(p, range(len(units)), units)
        return [lam * u[i] + (1 - lam) * share[i] for i in range(len(units))]


INF = float("inf")


class BusPolicy(RolePolicy):
    """Roles as physical buses, with a spike / braking rule for sprinters.

    Architectures (arch):
      single      every unit on one passive DC bus (a normal pack)
      hess        anchors on the direct bus, sprinters behind one converter
      three_bus   anchors on the direct bus, mediators behind converter M,
                  sprinters behind converter S; units are switched between
                  buses by contactors when the cadence changes their role
      per_module  every unit behind its own converter (fully controllable)

    Dispatch, every step:
      1. sprinters absorb braking first (all negative power they can take)
         and cover the part of a positive demand above `spike_kw`
      2. alignment: sprinters are pulled back to `sprint_target` charge
         ("pool" = the charge level of the non-sprinters);
         the counter-flow is carried by mediators (else anchors)
      3. mediators carry `rest` x their capacity share of the remaining load
         (rest < 1 lets the cadence rest worn units on the mediator bus)
      4. anchors carry the rest; anything a bus cannot take spills to the
         other buses' headroom, and what is left is unserved (for braking:
         lost to the friction brakes)
    """

    def __init__(self, units, dt, arch="three_bus", initial=None, mode="fixed",
                 groups=None, rotate_every_s=2 * 3600, spike_kw=20.0,
                 sprint_target=0.5, k_align_per_h=4.0, conv_kw=None, rest=1.0,
                 wear_k=1.3, label=None, med_first_braking=False):
        if arch not in ("single", "hess", "three_bus", "per_module"):
            raise ValueError(arch)
        initial = list(initial) if initial else ["anchor"] * len(units)
        counts = tuple(initial.count(r) for r in ROLES)
        super().__init__(units, dt, counts=counts, mode=mode, rotate_every_s=rotate_every_s,
                         wear_k=wear_k, initial=initial, groups=groups)
        self.arch = arch
        self.spike = spike_kw
        self.s_target = sprint_target
        self.k_align = k_align_per_h
        self.conv = {"anchor": INF, "mediator": INF, "sprinter": INF}
        if conv_kw:
            self.conv.update(conv_kw)
        self.rest = rest
        self.med_first = med_first_braking
        self.realloc = arch in ("single", "per_module")
        self.name = label or f"{arch} {mode}"
        # per-module: health-steered weights for the non-sprinter units
        self.weights = [u.capacity for u in units]
        self._last_rate = [(0.0, 0.0)] * len(units)

    def on_converter(self, i):
        if self.arch == "single":
            return False
        if self.arch == "per_module":
            return True
        return self.assign[i] != "anchor"

    def _steer_weights(self):
        rates = []
        for i, u in enumerate(self.units):
            d, th = u.d_cycle(self.wear_k) + u.d_crate, u.throughput_kwh
            d0, th0 = self._last_rate[i]
            self._last_rate[i] = (d, th)
            rates.append((d - d0) / (th - th0) if th > th0 else None)
        known = [r for r in rates if r]
        if known:
            mean = sum(known) / len(known)
            self.weights = [u.capacity * ((mean / r) if r else 1.0)
                            for u, r in zip(self.units, rates)]

    def _bus_caps(self, members, lims, role):
        dis = min(self.conv[role], sum(lims[i][0] for i in members))
        chg = min(self.conv[role], sum(lims[i][1] for i in members))
        return dis, chg

    @staticmethod
    def _spread(power, members, lims, weights=None):
        """Split a bus's power across its members in proportion to each
        member's limit in that direction (passive sharing on a bus)."""
        out = {}
        if not members:
            return out
        k = 0 if power >= 0 else 1
        w = {i: lims[i][k] * (weights[i] if weights else 1.0) for i in members}
        tot = sum(w.values())
        if tot <= 0:
            w = {i: 1.0 for i in members}
            tot = float(len(members))
        for i in members:
            out[i] = power * w[i] / tot
        return out

    def dispatch(self, t, p):
        if t >= self.next_rotation:
            self._rotate()
            if self.arch == "per_module":
                self._steer_weights()
            self.next_rotation += self.rotate_every
        units, dt = self.units, self.dt
        lims = [x.limits(dt) for x in units]
        A = [i for i, r in enumerate(self.assign) if r == "anchor"]
        M = [i for i, r in enumerate(self.assign) if r == "mediator"]
        S = [i for i, r in enumerate(self.assign) if r == "sprinter"]
        u = [0.0] * len(units)

        # 1-2. sprinters: braking first, spikes, plus alignment
        s_dis, s_chg = self._bus_caps(S, lims, "sprinter") if S else (0.0, 0.0)
        if p < 0:
            s_base = max(p, -s_chg)
        elif p > self.spike:
            s_base = min(p - self.spike, s_dis)
        else:
            s_base = 0.0
        s = s_base
        if S:
            cap_s = sum(units[i].capacity for i in S)
            soc_s = sum(units[i].soc * units[i].capacity for i in S) / cap_s
            if self.s_target == "pool":
                rest_ = A + M
                tgt = (sum(units[i].soc * units[i].capacity for i in rest_) /
                       sum(units[i].capacity for i in rest_)) if rest_ else soc_s
            else:
                tgt = self.s_target
            s = min(s_dis, max(-s_chg, s_base + self.k_align * cap_s * (soc_s - tgt)))
        align = s - s_base            # >0: sprinters push energy out to the LFP side
        base = p - s_base             # what the non-sprinters carry before alignment

        # 3. mediators
        lfp = A + M
        cap_l = sum(units[i].capacity for i in lfp) or 1.0
        m = 0.0
        if M:
            m_dis, m_chg = self._bus_caps(M, lims, "mediator")
            share = sum(units[i].capacity for i in M) / cap_l
            if self.med_first and base - align < 0:
                # mediators (e.g. the heated group) take all LFP-side charging first
                m = max(-m_chg, base - align)
            else:
                m = min(m_dis, max(-m_chg, self.rest * share * base - align))
        # 4. anchors take the rest, spill to other buses' headroom
        a = base - align - m
        a_dis, a_chg = self._bus_caps(A, lims, "anchor") if A else (0.0, 0.0)
        if a > a_dis:
            extra = a - a_dis
            a = a_dis
            if M:
                take = min(extra, max(0.0, m_dis - m)); m += take; extra -= take
            if S:
                take = min(extra, max(0.0, s_dis - s)); s += take; extra -= take
            a += extra                        # left on anchors -> clipped -> unserved
        elif a < -a_chg:
            extra = a + a_chg                 # negative
            a = -a_chg
            if M:
                take = max(extra, min(0.0, -m_chg - m)); m += take; extra -= take
            if S:
                take = max(extra, min(0.0, -s_chg - s)); s += take; extra -= take
            a += extra

        if self.arch == "per_module":
            for i, v in self._spread(a + m, lfp, lims, self.weights).items():
                u[i] += v
        else:
            for i, v in self._spread(a, A, lims).items():
                u[i] += v
            for i, v in self._spread(m, M, lims).items():
                u[i] += v
        for i, v in self._spread(s, S, lims).items():
            u[i] += v
        if not A and not M and not S:
            raise ValueError("no units")
        return u


class HeatedBusPolicy(BusPolicy):
    """BusPolicy plus heaters, for cold operation.

    heat = "none"   no heating on the road
           "pack"   thermostat on every heatable unit (whole-pack heating)
           "group"  thermostat only on the current mediators (the heated group)

    `phase` is a zero-argument callable returning "drive", "depot" or "rest".
    On the road ("drive"), heaters draw from the pool, capped at `heater_kw`.
    At the depot ("depot", while charging), every unit in `depot_heatable`
    is held at `depot_setpoint` before it is charged (standard practice for
    LFP in the cold; the charger supplies it). The cadence and the heated
    group's braking priority are active only on the road.

    dump = True: braking power that no unit can absorb goes into the heaters
    (up to `dump_kw` in total, units below `t_max`) instead of the friction
    brakes: first the heated set, then, with prewarm_next, the units that
    the cadence will rotate into the group next (warming resting modules).
    """

    def __init__(self, units, dt, heat="group", heatable=None, setpoint=15.0,
                 heater_kw=3.0, tau_h_s=120.0, dump=False, dump_kw=6.0, t_max=30.0,
                 prewarm_next=False, phase=None, depot_setpoint=None,
                 depot_heatable=None, **kw):
        super().__init__(units, dt, **kw)
        if heat not in ("none", "pack", "group"):
            raise ValueError(heat)
        self.heat = heat
        self.heatable = list(range(len(units))) if heatable is None else list(heatable)
        self.setpoint, self.heater_kw, self.tau_h = setpoint, heater_kw, tau_h_s
        self.dump, self.dump_kw, self.t_max = dump, dump_kw, t_max
        self.prewarm_next = prewarm_next
        self.phase = phase or (lambda: "drive")
        self.depot_setpoint = depot_setpoint
        self.depot_heatable = list(depot_heatable) if depot_heatable is not None else list(self.heatable)
        self._heat_now = 0.0
        self._med_first_on_shift = self.med_first
        self.heat_kwh = {"drive": 0.0, "depot": 0.0, "rest": 0.0}

    def dispatch(self, t, p):
        if self.phase() == "drive":
            self.med_first = self._med_first_on_shift
        else:
            # off shift: no heated-group priority, cadence paused
            self.med_first = False
            self.next_rotation = max(self.next_rotation, t + self.rotate_every)
        return super().dispatch(t, p)

    def _thermostat(self, idx, setpoint, dt):
        q = {}
        for i in idx:
            u = self.units[i]
            err = setpoint - u.temp
            if err > -0.5:
                q[i] = max(0.0, u.c_th * err / self.tau_h + (u.temp - u.t_amb) / u.r_th)
        total = sum(q.values())
        if total <= 0:
            return 0.0
        scale = min(1.0, self.heater_kw / total)
        for i, v in q.items():
            self.units[i].add_heat(v * scale, dt)
        return total * scale

    def extra_load(self, t, dt):
        self._heat_now = 0.0
        ph = self.phase()
        if ph == "drive" and self.heat != "none":
            self._heat_now = self._thermostat(self.heated_set(), self.setpoint, dt)
        elif ph == "depot" and self.depot_setpoint is not None:
            self._heat_now = self._thermostat(self.depot_heatable, self.depot_setpoint, dt)
        self.heat_kwh[ph] = self.heat_kwh.get(ph, 0.0) + self._heat_now * dt / 3600.0
        return self._heat_now

    def heated_set(self):
        if self.heat == "pack":
            return list(self.heatable)
        if self.heat == "group":
            return [i for i in self.heatable if self.assign[i] == "mediator"]
        return []

    def _peek_next(self):
        """The assignment the next ring rotation will produce."""
        n = len(self.units)
        if self.mode != "ring":
            return list(self.assign)
        nxt = list(self.assign)
        if self.groups:
            for g in sorted(set(self.groups)):
                idx = [i for i in range(n) if self.groups[i] == g]
                roles = [self.assign[i] for i in idx]
                roles = roles[-1:] + roles[:-1]
                for i, r in zip(idx, roles):
                    nxt[i] = r
            return nxt
        return self.assign[-1:] + self.assign[:-1]

    def dump_overflow(self, kw, t, dt):
        if not self.dump or self.heat == "none" or self.phase() != "drive":
            return 0.0
        room = max(0.0, self.dump_kw - self._heat_now)
        took = 0.0
        tiers = [self.heated_set()]
        if self.prewarm_next:
            nxt = self._peek_next()
            cur = set(tiers[0])
            tiers.append([i for i in self.heatable if nxt[i] == "mediator" and i not in cur])
        for tier in tiers:
            tier = [i for i in tier if self.units[i].temp < self.t_max]
            if not tier or room <= 0 or kw - took <= 0:
                continue
            give = min(kw - took, room)
            cap = sum(self.units[i].c_th for i in tier)
            for i in tier:
                self.units[i].add_heat(give * self.units[i].c_th / cap, dt)
            took += give
            room -= give
        return took
