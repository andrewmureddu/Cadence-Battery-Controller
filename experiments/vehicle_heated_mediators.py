#!/usr/bin/env python3
"""Experiment 4: heated mediator group on cold vehicle duty.

Idea under test: in the cold, the scarce thing is LFP that is warm enough
to accept charge. Heating the whole pack is slow and costly; heating a few
modules is fast and cheap. A small heated group (the mediators) becomes the
warm sponge that braking energy, and the LTO's drain, go into. The cadence
rotates which modules form the group, so the hard duty is shared, and
modules rotated out stay warm for a while and keep absorbing as they rest.

Excess energy: braking power that no cell can accept is, optionally, put
into the heaters instead of the friction brakes: first the current group,
then the modules due to join the group next (pre-warming resting modules).

Setup:
  ambient -10 C; pack modules have real thermal mass (7.5 kJ/K per kWh) and
  insulation (4 h cooling time constant); no heat flow between modules
  (assumes the heated group can be thermally separated)
  heaters: 3 kW thermostat budget in every heated variant, drawn from the
  pack while driving; overflow heating up to 6 kW total, modules < 30 C
  setpoints: whole pack 10 C, heated group 20 C
  start: "cold soak" (the pack sits at -10 C ambient overnight) or "depot
  preheat" (before each shift, whatever a variant heats on the road is
  pre-warmed from the grid to its setpoint)
  depot: every variant heats all LFP to 5 C before charging (grid power),
  as LFP packs do in the cold; variants differ only in road heating
  3 consecutive days are simulated so the rotation carries over
  pools and duty as in experiment 3 (equal cell cost, 6 h driving/day,
  v0 urban / mountain traces, depot charge, rest)

Yearly cost = cells + hardware (converters $40/kW, bus selectors
$50/module, heater element $20 per LFP module + $150 controller in every
pack, thermal separation $30 per module that can be in the heated group;
all over 12 years) + energy (friction
braking + electrical losses + heater energy + grid preheat) at $0.20/kWh.

Predictions, written before the first run:
  H1. Whole-pack heating from the pack helps braking capture after a cold
      soak, but the heater energy eats much of the gain; group heating
      reaches useful charge acceptance sooner for less energy.
  H2. LFP-only with a heated group (no LTO) gets close to the LTO hybrid's
      braking capture at lower cost: warm LFP substitutes for LTO.
  H3. In the mixed pack, heated mediators beat the unheated 2-bus hybrid
      only modestly, because the hybrid already captures 99-100%.
  H4. Rotating the heated group costs more heater energy (newcomers start
      cold) but leaves warm resting modules; braking capture up, cost about
      the same, LFP life spread narrower.
  H5. Putting overflow into the heaters cuts the heater energy drawn from
      the pack, most on mountain descents.
  H6. With depot preheat the differences shrink.

Results vs predictions (3-day runs; see docs/heated-mediators.md):
  H1 half right: the group uses about half the heater energy, but whole-pack
     heating wins on cost (spreads wear, ~2x the charge acceptance).
  H2 close on urban only; on the mountain the fixed group saturates (82%).
     Whole-pack heating of LFP-only beats the LTO hybrid on the mountain.
  H3 rejected: heated mediators make the mixed pack 25-40% dearer.
  H4 confirmed where the group saturates (mountain: 82% -> 98% capture,
     -13% cost); a net cost on urban, where nothing saturates.
  H5 confirmed but small: 0.5-0.6 kWh/day of braking turned into heat.
  H6 slightly; ranking unchanged.

Run:  python3 experiments/vehicle_heated_mediators.py
"""

import argparse
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cadence.policies import HeatedBusPolicy  # noqa: E402
from cadence.sim import run  # noqa: E402
from cadence.units import BatteryUnit  # noqa: E402
from vehicle_three_bus import (CONV_COST, ENERGY_PRICE, HW_YEARS, LFP_COST, LFP_DERATE,  # noqa: E402
                               LTO_COST, SELECTOR_COST, WEAR_K, VehicleDay, load_trace)

AMBIENT = -10.0
CTH_PER_KWH = 7.5          # kJ/K per kWh of LFP module
LTO_CTH = 6.0              # kJ/K per 0.4 kWh LTO module
TAU_COOL_S = 4 * 3600.0    # insulation time constant
HEATER_ELEMENT, THERMAL_SEP, HEATER_CTRL = 20.0, 30.0, 150.0
PACK_SET, GROUP_SET, DEPOT_SET = 10.0, 20.0, 5.0


def make_lfp(name, kwh, rng):
    c_th = CTH_PER_KWH * kwh
    u = BatteryUnit(name, capacity_kwh=kwh * (1 + rng.uniform(-.05, .05)), p_max_kw=3.0 * kwh,
                    soc=0.9, r_cell=0.02 * (1 + rng.uniform(-.15, .15)),
                    t_amb=AMBIENT, c_th_kj_per_k=c_th, r_th_k_per_kw=TAU_COOL_S / c_th,
                    cycles_to_eol=4000.0, crate_gamma=0.3, calendar_years=15.0,
                    chg_derate=LFP_DERATE, chg_cold_stress=2.0,
                    conv_fixed_kw=0.02, conv_lin=0.015, conv_min_kw=0.05,
                    aging_mult=1 + rng.uniform(-.1, .1))
    u.kind, u.cost = "LFP", kwh * LFP_COST
    return u


def make_lto(name, rng):
    u = BatteryUnit(name, capacity_kwh=0.4 * (1 + rng.uniform(-.05, .05)), p_max_kw=8.0,
                    soc=0.5, r_cell=0.02 * (1 + rng.uniform(-.15, .15)),
                    t_amb=AMBIENT, c_th_kj_per_k=LTO_CTH, r_th_k_per_kw=TAU_COOL_S / LTO_CTH,
                    cycles_to_eol=20000.0, crate_gamma=0.01, calendar_years=25.0,
                    conv_fixed_kw=0.02, conv_lin=0.015, conv_min_kw=0.05,
                    aging_mult=1 + rng.uniform(-.1, .1))
    u.kind, u.cost = "LTO", 0.4 * LTO_COST
    return u


def lfp_only(seed):
    rng = random.Random(seed)
    return [make_lfp(f"L{i:02d}", 5.0, rng) for i in range(15)]


def mixed(seed):
    rng = random.Random(seed)
    return [make_lfp(f"L{i:02d}", 6.5, rng) for i in range(10)] + \
           [make_lto(f"T{i:02d}", rng) for i in range(5)]


L15 = list(range(15))
L10 = list(range(10))
G_LFP = dict(arch="three_bus", initial=["anchor"] * 12 + ["mediator"] * 3,
             conv_kw={"mediator": 40.0}, med_first_braking=True,
             heat="group", setpoint=GROUP_SET, heatable=L15)
G_MIX = dict(arch="three_bus", initial=["anchor"] * 7 + ["mediator"] * 3 + ["sprinter"] * 5,
             groups=["LFP"] * 10 + ["LTO"] * 5, conv_kw={"mediator": 30.0, "sprinter": 40.0},
             med_first_braking=True, heat="group", setpoint=GROUP_SET, heatable=L10)
ROT = dict(mode="ring", dump=True, prewarm_next=True)

# label, pool, kwargs, converter kW, switched modules, thermally separable modules
CASES = [
    ("LFP-only, no heat", lfp_only, dict(arch="single", heat="none"), 0, 0, 0),
    ("LFP-only, whole-pack heat", lfp_only,
     dict(arch="single", heat="pack", setpoint=PACK_SET, heatable=L15), 0, 0, 0),
    ("LFP-only, heated group, fixed", lfp_only, dict(G_LFP), 40, 0, 3),
    ("LFP-only, heated group, rotating", lfp_only, dict(G_LFP, mode="ring"), 40, 15, 15),
    ("LFP-only, heated group, rotating + overflow heat", lfp_only, dict(G_LFP, **ROT), 40, 15, 15),
    ("mixed, 2-bus, no heat", mixed,
     dict(arch="hess", initial=["anchor"] * 10 + ["sprinter"] * 5, conv_kw={"sprinter": 40.0},
          heat="none"), 40, 0, 0),
    ("mixed, 2-bus, whole-pack heat", mixed,
     dict(arch="hess", initial=["anchor"] * 10 + ["sprinter"] * 5, conv_kw={"sprinter": 40.0},
          heat="pack", setpoint=PACK_SET, heatable=L10), 40, 0, 0),
    ("mixed, heated mediators, fixed", mixed, dict(G_MIX), 70, 0, 3),
    ("mixed, heated mediators, rotating", mixed, dict(G_MIX, mode="ring"), 70, 10, 10),
    ("mixed, heated mediators, rotating + overflow heat", mixed, dict(G_MIX, **ROT), 70, 10, 10),
]


def run_case(label, pool_fn, kw, conv_kw, switched, separable, trace, preheat, args):
    units = pool_fn(args.seed)
    lfp_idx = [i for i, u in enumerate(units) if u.kind == "LFP"]
    kw = dict(kw)
    box = {"pol": None, "preheat_kwh": 0.0}

    def day_start():
        pol = box["pol"]
        if preheat and pol.heat != "none":
            for i in pol.heated_set():
                u = units[i]
                if u.temp < pol.setpoint:
                    box["preheat_kwh"] += u.c_th * (pol.setpoint - u.temp) / 3600.0
                    u.temp = pol.setpoint

    day = VehicleDay(trace, units, args.hours, days=args.days, on_day_start=day_start)
    pol = HeatedBusPolicy(units, 1.0, rotate_every_s=args.rotate_h * 3600, label=label,
                          heater_kw=3.0, dump_kw=6.0, phase=lambda: day.phase,
                          depot_setpoint=DEPOT_SET, depot_heatable=lfp_idx, **kw)
    box["pol"] = pol
    info = run(units, pol, day, 1.0, k_pool_per_h=0.0, phase=lambda: day.phase)
    n = args.days
    lfp = [units[i] for i in lfp_idx]
    lto = [u for u in units if u.kind == "LTO"]
    life = lambda u: n / (u.damage(WEAR_K) * 365.0)
    lfp_l = [life(u) for u in lfp]
    cell = sum(u.cost * u.damage(WEAR_K) * 365.0 / n for u in units)
    hw_cap = conv_kw * CONV_COST + switched * SELECTOR_COST
    hw_cap += len(lfp) * HEATER_ELEMENT + HEATER_CTRL      # every pack: depot heaters
    hw_cap += separable * THERMAL_SEP                       # heated group must be separable
    hw = hw_cap / HW_YEARS
    loss = sum(u.loss_kwh for u in units) / n
    lost = info["unserved_chg_by_phase"].get("drive", 0.0) / n   # braking -> friction brakes
    road_heat = pol.heat_kwh.get("drive", 0.0) / n
    depot_heat = pol.heat_kwh.get("depot", 0.0) / n
    pre = box["preheat_kwh"] / n
    energy_kwh = lost + loss + road_heat + depot_heat + pre
    plate = sum(u.d_plate for u in lfp) / max(sum(u.damage(WEAR_K) for u in lfp), 1e-12)
    return {
        "label": label,
        "regen": 100.0 * (1 - lost * n / day.braking_kwh) if day.braking_kwh else 0.0,
        "road_heat": road_heat, "depot_heat": depot_heat, "preheat": pre,
        "dumped": info["dumped_kwh"] / n,
        "lfp_mean": sum(lfp_l) / len(lfp_l), "lfp_first": min(lfp_l),
        "lfp_spread": (max(lfp_l) - min(lfp_l)) / (sum(lfp_l) / len(lfp_l)),
        "plate_pct": 100 * plate,
        "lto": (sum(life(u) for u in lto) / len(lto)) if lto else None,
        "cell": cell, "hw": hw, "energy": energy_kwh * 365.0 * ENERGY_PRICE,
        "total": cell + hw + energy_kwh * 365.0 * ENERGY_PRICE,
        "derate": info["unserved_dis_kwh"] / n,
        "charge_h": sum(day.charge_hours) / max(len(day.charge_hours), 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=6.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--rotate-h", type=float, default=1.0)
    ap.add_argument("--days", type=int, default=3, help="consecutive days simulated")
    ap.add_argument("--routes", default="urban,mountain")
    ap.add_argument("--starts", default="cold,preheat")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    lines = []

    def emit(s=""):
        print(s)
        lines.append(s)

    emit(f"# Heated mediators, ambient {AMBIENT:g} C: {args.hours:g} h driving/day, {args.days} days, "
         f"seed {args.seed}, rotation every {args.rotate_h:g} h")
    emit()
    emit("v0 synthetic drive traces; napkin prices, thermal and cold-charge values. "
         "Every variant heats its LFP to 5 C before depot charging (grid power). "
         "Per-day values are averages over the simulated days; yearly costs assume 365 such days.")
    for route in args.routes.split(","):
        trace = load_trace(route)
        for start in args.starts.split(","):
            res = []
            for label, pool_fn, kw, ckw, sw, hh in CASES:
                t0 = time.time()
                res.append(run_case(label, pool_fn, kw, ckw, sw, hh, trace, start == "preheat", args))
                print(f"  {route} {start} {label}: {time.time()-t0:.0f}s", file=sys.stderr)
            best = min(r["total"] for r in res)
            emit()
            emit(f"## {route}, {'cold soak' if start == 'cold' else 'depot preheat'}")
            emit()
            emit("| variant | braking captured | road heat kWh/day | depot heat kWh/day | preheat kWh/day "
                 "| overflow into heat kWh/day | LFP life mean / first (yr) | LFP spread "
                 "| cold-charge share of LFP wear | LTO life (yr) | depot charge h | cells $/yr "
                 "| hardware $/yr | energy $/yr | **total $/yr** |")
            emit("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
            for r in res:
                lto = f"{r['lto']:.0f}" if r["lto"] else "-"
                tot = f"**{r['total']:,.0f}**" if r["total"] == best else f"{r['total']:,.0f}"
                emit(f"| {r['label']} | {r['regen']:.0f}% | {r['road_heat']:.1f} | {r['depot_heat']:.1f} "
                     f"| {r['preheat']:.1f} | {r['dumped']:.2f} | {r['lfp_mean']:.1f} / {r['lfp_first']:.1f} "
                     f"| {100*r['lfp_spread']:.0f}% | {r['plate_pct']:.0f}% | {lto} | {r['charge_h']:.1f} "
                     f"| {r['cell']:,.0f} | {r['hw']:,.0f} | {r['energy']:,.0f} | {tot} |")
    if args.out:
        with open(args.out, "w") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
