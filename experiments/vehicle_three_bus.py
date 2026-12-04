#!/usr/bin/env python3
"""Experiment 3: three-bus architecture on vehicle duty (spikes + braking).

The LTO's job here is the one it is meant for: deliver power for spikes and
absorb braking energy. LFP's weak spot is made explicit: its charge
acceptance falls in the cold (2C at 25 C -> 0.2C at -10 C, napkin values)
and cold charging adds wear (plating risk). Braking power that no unit can
absorb goes to the friction brakes and is lost.

Architectures:
  single bus     every module on one passive DC bus (a normal pack)
  per-module     every module behind its own converter (fully controllable)
  2-bus hybrid   LFP on the direct bus, LTO behind one converter
  three-bus      anchors on the direct bus, mediators behind converter M,
                 sprinters behind converter S; contactors switch modules
                 between buses when the cadence changes their role

Pools (equal cell cost, $7.5k at $100/kWh LFP, $500/kWh LTO):
  LFP-only  15 x 5.0 kWh LFP
  mixed     10 x 6.5 kWh LFP + 5 x 0.4 kWh LTO (20C, cold-tolerant)

Duty: a v0 drive trace (drive + HVAC power) repeated for a shift, then a
depot charge at 11 kW back to 90%, then rest to 24 h. Pack temperature is
held at the scenario temperature by thermal management.

Cold-charging wear (napkin): charging LFP below 15 C adds
  2 x (15 - T)/25 x (charge rate / cold charge limit)
cycle-equivalents per full cycle charged (about 3x normal wear when
charging at the limit at -10 C). Cold slows calendar aging but never
slows cycling wear.

Yearly cost = cell wear (replacement cost x life used per year)
            + power hardware (converters $40/kW, bus selectors $50/module,
              spread over 12 years)
            + energy lost (friction braking + electrical losses) at $0.20/kWh
All prices are napkin values.

Predictions, written before the first run:
  V1. At 25 C, LFP-only on a single bus is cheapest: warm LFP accepts
      braking power fine, so the LTO has little to add.
  V2. At 0 C and -10 C, LFP-only loses most braking energy to friction and
      takes cold-charging wear; every architecture with LTO captures much
      more braking energy and spares the LFP.
  V3. Mixed three-bus with steering gets LFP life close to per-module
      converters at a fraction of the converter cost.
  V4. LFP-only three-bus (LFP sprinters, roles rotated through all units)
      loses to the LFP-only single bus, as in frequency regulation.
  V5. The 2-bus hybrid and three-bus fixed are close; the mediator bus pays
      only through steering.

Results vs predictions (see docs/three-bus-vehicle.md):
  V1 confirmed (LFP-only also wins at 0 C: 0.5C acceptance is enough).
  V2 confirmed at -10 C only: hybrid captures 99-100% of braking vs 64-70%
     and is cheapest overall.
  V3 rejected: the plain 2-bus hybrid already matches per-module LFP life.
  V4 confirmed.
  V5 rejected: three-bus fixed is worse; its mediator bus splits the LFP's
     cold charge acceptance, so the LTO cannot drain and braking is lost.
     Rotation recovers most of that (state reset), steering narrows spread.

Run:  python3 experiments/vehicle_three_bus.py [--hours 6] [--seed 1]
"""

import argparse
import csv
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from cadence.policies import BusPolicy  # noqa: E402
from cadence.sim import run  # noqa: E402
from cadence.units import BatteryUnit  # noqa: E402

V0 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "archive", "v0-battery-sketch")
TRACES = {
    "urban": "stress_urban_heatwave_42C_45min_LFP_LTO.csv",
    "mountain": "stress_mountain_hot_35C_60min_LFP_LTO.csv",
}
LFP_DERATE = [(-10.0, 0.2), (0.0, 0.5), (10.0, 1.0), (25.0, 2.0)]   # max charge C-rate
LFP_COST, LTO_COST = 100.0, 500.0     # $/kWh
CONV_COST, SELECTOR_COST, HW_YEARS = 40.0, 50.0, 12.0
ENERGY_PRICE = 0.20                   # $/kWh
WEAR_K = 1.3


def load_trace(name):
    """Drive + HVAC power from a v0 trace, averaged to 1 s, in kW."""
    with open(os.path.join(V0, TRACES[name])) as f:
        rows = list(csv.DictReader(f))
    dt = float(rows[1]["time_s"]) - float(rows[0]["time_s"])
    per = int(round(1.0 / dt))
    p = [(float(r["P_drive_W"]) + float(r["P_hvac_W"])) / 1e3 for r in rows]
    return [sum(p[i:i + per]) / per for i in range(0, len(p) - per + 1, per)]


class VehicleDay:
    """Each day: drive for `hours` ("drive"), charge at the depot to `full`
    ("depot"), then rest ("rest"). `days` consecutive days, state carried
    over. `on_day_start` (optional) is called before each day's drive."""

    def __init__(self, trace, units, hours, charger_kw=11.0, full=0.9, days=1,
                 on_day_start=None):
        self.trace, self.units, self.hours = trace, units, hours
        self.charger, self.full = charger_kw, full
        self.days, self.on_day_start = days, on_day_start
        self.braking_kwh = 0.0
        self.phase = "drive"
        self.charge_hours = []

    def _lfp_soc(self):
        lfp = [u for u in self.units if u.kind == "LFP"]
        return sum(u.soc * u.capacity for u in lfp) / sum(u.capacity for u in lfp)

    def __iter__(self):
        n_drive = int(self.hours * 3600)
        for _ in range(self.days):
            self.phase = "drive"
            if self.on_day_start:
                self.on_day_start()
            for i in range(n_drive):
                p = self.trace[i % len(self.trace)]
                if p < 0:
                    self.braking_kwh += -p / 3600.0
                yield p
            t = n_drive
            self.phase = "depot"
            while t < 86400 and self._lfp_soc() < self.full:
                yield -self.charger
                t += 1
            self.charge_hours.append((t - n_drive) / 3600.0)
            self.phase = "rest"
            while t < 86400:
                yield 0.0
                t += 1


def make_lfp(name, kwh, temp, rng):
    u = BatteryUnit(name, capacity_kwh=kwh * (1 + rng.uniform(-.05, .05)), p_max_kw=3.0 * kwh,
                    soc=0.9, r_cell=0.02 * (1 + rng.uniform(-.15, .15)),
                    t_amb=temp, c_th_kj_per_k=45.0, r_th_k_per_kw=2.0,
                    cycles_to_eol=4000.0, crate_gamma=0.3, calendar_years=15.0,
                    chg_derate=LFP_DERATE, chg_cold_stress=2.0,
                    conv_fixed_kw=0.02, conv_lin=0.015, conv_min_kw=0.05,
                    aging_mult=1 + rng.uniform(-.1, .1))
    u.kind, u.cost = "LFP", kwh * LFP_COST
    return u


def make_lto(name, temp, rng):
    u = BatteryUnit(name, capacity_kwh=0.4 * (1 + rng.uniform(-.05, .05)), p_max_kw=8.0,
                    soc=0.5, r_cell=0.02 * (1 + rng.uniform(-.15, .15)),
                    t_amb=temp, c_th_kj_per_k=3.0, r_th_k_per_kw=2.0,
                    cycles_to_eol=20000.0, crate_gamma=0.01, calendar_years=25.0,
                    conv_fixed_kw=0.02, conv_lin=0.015, conv_min_kw=0.05,
                    aging_mult=1 + rng.uniform(-.1, .1))
    u.kind, u.cost = "LTO", 0.4 * LTO_COST
    return u


def lfp_only(seed, temp):
    rng = random.Random(seed)
    return [make_lfp(f"L{i:02d}", 5.0, temp, rng) for i in range(15)]


def mixed(seed, temp):
    rng = random.Random(seed)
    return [make_lfp(f"L{i:02d}", 6.5, temp, rng) for i in range(10)] + \
           [make_lto(f"T{i:02d}", temp, rng) for i in range(5)]


MIX_INIT = ["anchor"] * 7 + ["mediator"] * 3 + ["sprinter"] * 5
MIX_GROUPS = ["LFP"] * 10 + ["LTO"] * 5

# (label, pool, policy kwargs, converter kW, switched modules)
CASES = [
    ("LFP-only, single bus", lfp_only, dict(arch="single"), 0, 0),
    ("LFP-only, per-module, steered", lfp_only, dict(arch="per_module"), 15 * 15.0, 0),
    ("LFP-only, three-bus ring (all rotate)", lfp_only,
     dict(arch="three_bus", mode="ring", initial=["anchor"] * 8 + ["mediator"] * 3 + ["sprinter"] * 4,
          sprint_target="pool", conv_kw={"mediator": 30.0, "sprinter": 40.0}), 70.0, 15),
    ("mixed, 2-bus hybrid", mixed,
     dict(arch="hess", initial=["anchor"] * 10 + ["sprinter"] * 5,
          conv_kw={"sprinter": 40.0}), 40.0, 0),
    ("mixed, three-bus fixed", mixed,
     dict(arch="three_bus", initial=MIX_INIT, conv_kw={"mediator": 30.0, "sprinter": 40.0}), 70.0, 0),
    ("mixed, three-bus ring (LFP rotate)", mixed,
     dict(arch="three_bus", mode="ring", initial=MIX_INIT, groups=MIX_GROUPS,
          conv_kw={"mediator": 30.0, "sprinter": 40.0}), 70.0, 10),
    ("mixed, three-bus steer, rest bus", mixed,
     dict(arch="three_bus", mode="steer", initial=MIX_INIT, groups=MIX_GROUPS, rest=0.7,
          conv_kw={"mediator": 30.0, "sprinter": 40.0}), 70.0, 10),
    ("mixed, per-module, steered", mixed,
     dict(arch="per_module", initial=["anchor"] * 10 + ["sprinter"] * 5), 10 * 19.5 + 5 * 8.0, 0),
]


def run_case(label, pool_fn, kw, conv_kw_total, switched, trace, temp, args):
    units = pool_fn(args.seed, temp)
    pol = BusPolicy(units, 1.0, rotate_every_s=args.rotate_h * 3600, label=label, **kw)
    day = VehicleDay(trace, units, args.hours)
    info = run(units, pol, day, 1.0, k_pool_per_h=0.0, phase=lambda: day.phase)
    lfp = [u for u in units if u.kind == "LFP"]
    lto = [u for u in units if u.kind == "LTO"]
    life = lambda u: 1.0 / (u.damage(WEAR_K) * 365.0)
    lfp_l = [life(u) for u in lfp]
    cell = sum(u.cost * u.damage(WEAR_K) * 365.0 for u in units)
    hw = (conv_kw_total * CONV_COST + switched * SELECTOR_COST) / HW_YEARS
    loss = sum(u.loss_kwh for u in units)
    lost = info["unserved_chg_by_phase"].get("drive", 0.0)   # braking -> friction brakes
    energy = (lost + loss) * 365.0 * ENERGY_PRICE
    return {
        "label": label,
        "regen": 100.0 * (1 - lost / day.braking_kwh) if day.braking_kwh else 0.0,
        "lost_kwh": lost,
        "derate_kwh": info["unserved_dis_kwh"],
        "loss_kwh": loss,
        "lfp_mean": sum(lfp_l) / len(lfp_l),
        "lfp_first": min(lfp_l),
        "lfp_spread": (max(lfp_l) - min(lfp_l)) / (sum(lfp_l) / len(lfp_l)),
        "lto_mean": (sum(life(u) for u in lto) / len(lto)) if lto else None,
        "cell": cell, "hw": hw, "energy": energy, "total": cell + hw + energy,
        "end_soc": sum(u.soc * u.capacity for u in lfp) / sum(u.capacity for u in lfp),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=6.0, help="driving hours per day")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--rotate-h", type=float, default=1.0)
    ap.add_argument("--temps", default="25,0,-10")
    ap.add_argument("--routes", default="urban,mountain")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    lines = []

    def emit(s=""):
        print(s)
        lines.append(s)

    emit(f"# Vehicle duty, three-bus experiment: {args.hours:g} h driving/day, seed {args.seed}, "
         f"rotation every {args.rotate_h:g} h")
    emit()
    emit("Drive traces are the v0 synthetic traces (drive + HVAC). Prices and the LFP cold-charge "
         "limits are napkin values. Yearly costs assume this day repeats 365 times.")
    for route in args.routes.split(","):
        trace = load_trace(route)
        for temp in (float(x) for x in args.temps.split(",")):
            res = []
            for label, pool_fn, kw, ckw, sw in CASES:
                t0 = time.time()
                res.append(run_case(label, pool_fn, kw, ckw, sw, trace, temp, args))
                print(f"  {route} {temp:g}C {label}: {time.time()-t0:.0f}s", file=sys.stderr)
            best = min(r["total"] for r in res)
            emit()
            emit(f"## {route}, pack at {temp:g} C")
            emit()
            emit("| architecture | braking captured | LFP life mean / first (yr) | LFP spread | LTO life (yr) "
                 "| derate kWh/day | cells $/yr | hardware $/yr | energy lost $/yr | **total $/yr** |")
            emit("|---|---|---|---|---|---|---|---|---|---|")
            for r in res:
                lto = f"{r['lto_mean']:.0f}" if r["lto_mean"] else "-"
                tot = f"**{r['total']:,.0f}**" if r["total"] == best else f"{r['total']:,.0f}"
                emit(f"| {r['label']} | {r['regen']:.0f}% | {r['lfp_mean']:.1f} / {r['lfp_first']:.1f} "
                     f"| {100*r['lfp_spread']:.0f}% | {lto} | {r['derate_kwh']:.1f} | {r['cell']:,.0f} "
                     f"| {r['hw']:,.0f} | {r['energy']:,.0f} | {tot} |")
    if args.out:
        with open(args.out, "w") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
