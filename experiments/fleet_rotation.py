#!/usr/bin/env python3
"""Experiment 5: fleet-level rotation.

13 vehicles serve 12 routes every day (4 hard, 4 medium, 4 easy); one
vehicle rests as the spare. A vehicle is indivisible: it drives one route
or none. That is the condition under which rotation should beat sharing,
because sharing is impossible here.

Two scales:
  1. Route table: the detailed per-second simulator (cadence.sim) measures
     each route's daily pack wear at several states of health. An aged pack
     runs deeper cycles on the same route, so it wears faster, and below
     some health it cannot finish the hard route at all.
  2. Fleet: a day-by-day model over 20 years (cadence.fleet) using that
     table, with a shop that replaces one pack per day and a dispatcher
     that swaps in a capable vehicle when the planned one cannot do a route.

Routes (v0 synthetic traces, pack held at 25 C, 75 kWh LFP pack):
  hard   = 6 h urban      (~51 kWh; an aged pack can no longer finish it)
  medium = 6 h mountain   (~40 kWh, heavy braking)
  easy   = 3 h urban      (~26 kWh)
  rest   = parked (calendar aging only)

Costs: pack $7,500 + $500 labour per replacement; a route nobody can drive
costs $800 (subcontract / penalty); packs still in service at the end are
credited for the life they have left. Results averaged over seeds.

Predictions, written before the first run:
  F1. Fixed assignment: hard-route packs die much sooner, and as they age
      they can no longer do the hard route, so the dispatcher has to swap
      them around anyway.
  F2. Ring rotation evens out wear and uses less total pack life than fixed
      (aged packs stop running the hard route); but it synchronizes
      retirements, so replacements come in waves and routes fail while the
      shop catches up.
  F3. Steer-sync behaves like ring, with even tighter waves.
  F4. Steer-stagger matches ring on total wear and avoids the waves:
      lowest cost.
  F5. Most of the gain over fixed comes from keeping aged packs off the
      hard route, not from wear convexity.

Results vs predictions (10 seeds; see docs/fleet-rotation.md):
  F1 partly: hard-route packs retire first (5.8 yr vs 6.3-7.1), but the
     hard-route feasibility limit rarely binds.
  F2 rejected: ring uses the same total pack life, and manufacturing spread
     keeps its retirements from bunching badly.
  F3 confirmed strongly: synchronized retirements -> 12 in a month, 111
     failed routes, +45-60% cost (fleet starting new).
  F4 in mixed-age fleets (both knee settings); near-tie without a knee from
     new; loses (+9%) with a knee from new, when its life forecast is wrong.
  F5 rejected: without a knee no policy changes total wear; with a knee the
     gain (3-4% less pack life used) is the convexity itself.

Run:  python3 experiments/fleet_rotation.py [--seeds 10] [--years 20]
"""

import argparse
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cadence.fleet import Fleet  # noqa: E402
from cadence.policies import BusPolicy  # noqa: E402
from cadence.sim import run  # noqa: E402
from cadence.units import BatteryUnit  # noqa: E402
from vehicle_three_bus import LFP_DERATE, WEAR_K, VehicleDay, load_trace  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "results", "fleet_route_table.json")
ROUTES = {"hard": ("urban", 6.0), "medium": ("mountain", 6.0), "easy": ("urban", 3.0), "rest": ("urban", 0.0)}
SOHS = (1.0, 0.95, 0.9, 0.85, 0.8)
PACK_COST, LABOR, FAIL_COST = 7500.0, 500.0, 800.0
JOBS = ["hard"] * 4 + ["medium"] * 4 + ["easy"] * 4
N_VEHICLES = 13


def pack(soh):
    """15 x 5 kWh LFP modules aged to `soh` (capacity) with resistance growth."""
    units = []
    for i in range(15):
        u = BatteryUnit(f"L{i:02d}", capacity_kwh=5.0 * soh, p_max_kw=15.0, soc=0.9,
                        r_cell=0.02 * (1 + 2.5 * (1 - soh)), t_amb=25.0,
                        c_th_kj_per_k=45.0, r_th_k_per_kw=2.0,
                        cycles_to_eol=4000.0, crate_gamma=0.3, calendar_years=15.0,
                        chg_derate=LFP_DERATE, chg_cold_stress=2.0,
                        conv_fixed_kw=0.02, conv_lin=0.015, conv_min_kw=0.05)
        u.kind = "LFP"
        units.append(u)
    return units


def build_table():
    traces = {name: load_trace(name) for name in ("urban", "mountain")}
    table = {}
    for job, (trace, hours) in ROUTES.items():
        table[job] = {}
        for soh in SOHS:
            t0 = time.time()
            units = pack(soh)
            day = VehicleDay(traces[trace], units, hours)
            info = run(units, BusPolicy(units, 1.0, arch="single"), day, 1.0,
                       k_pool_per_h=0.0, phase=lambda: day.phase)
            dmg = sum(u.damage(WEAR_K) for u in units) / len(units)
            # damage() counts life to 80% capacity from new; an aged pack's
            # remaining wear is measured on the same scale
            table[job][str(soh)] = {"damage_per_day": dmg, "derate_kwh": info["unserved_dis_kwh"]}
            print(f"  table {job} soh={soh}: {dmg*365:.3f} life/yr, derate {info['unserved_dis_kwh']:.1f} kWh "
                  f"({time.time()-t0:.0f}s)", file=sys.stderr)
    os.makedirs(os.path.dirname(TABLE), exist_ok=True)
    with open(TABLE, "w") as f:
        json.dump(table, f, indent=1)
    return table


def interp(points, soh):
    """Linear interpolation over SoH grid; clamped extrapolation."""
    xs = sorted(points)
    if soh >= xs[-1]:
        return points[xs[-1]]
    if soh <= xs[0]:
        x0, x1 = xs[0], xs[1]
    else:
        x0 = max(x for x in xs if x <= soh)
        x1 = min(x for x in xs if x > soh)
    y0, y1 = points[x0], points[x1]
    return y0 + (y1 - y0) * (soh - x0) / (x1 - x0)


def make_model(table, derate_ok=0.5, knee=0.0, knee_soh=0.88):
    """knee > 0: late-life acceleration of the route-driven (cycling) part
    of wear, x(1 + knee * (knee_soh - soh) / 0.08) below knee_soh (e.g.
    knee = 4 -> 5x faster cycling wear at 80% SoH). Calendar wear (the
    "rest" rate) is unchanged."""
    dmg = {j: {float(s): v["damage_per_day"] for s, v in t.items()} for j, t in table.items()}
    der = {j: {float(s): v["derate_kwh"] for s, v in t.items()} for j, t in table.items()}

    def damage(job, soh):
        base = max(0.0, interp(dmg[job], soh))
        if knee and job != "rest" and soh < knee_soh:
            rest = max(0.0, interp(dmg["rest"], soh))
            base = rest + (base - rest) * (1.0 + knee * (knee_soh - soh) / 0.08)
        return base

    def feasible(job, soh):
        return job == "rest" or interp(der[job], soh) <= derate_ok

    return damage, feasible


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--years", type=float, default=20.0)
    ap.add_argument("--rebuild", action="store_true", help="re-measure the route table")
    ap.add_argument("--shop", type=int, default=1, help="replacements per day")
    ap.add_argument("--mixed-age", action="store_true",
                    help="start from a fleet already in service (packs spread through their life)")
    ap.add_argument("--knee", type=float, default=0.0,
                    help="late-life wear acceleration (0 = none, 4 = 5x cycling wear at 80%% SoH)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    if args.rebuild or not os.path.exists(TABLE):
        table = build_table()
    else:
        with open(TABLE) as f:
            table = json.load(f)
    damage, feasible = make_model(table, knee=args.knee)
    days = int(args.years * 365)

    lines = []

    def emit(s=""):
        print(s)
        lines.append(s)

    emit(f"# Fleet rotation: {N_VEHICLES} vehicles, 12 routes/day, {args.years:g} years, "
         f"{args.seeds} seeds, shop {args.shop} pack/day"
         + (f", aging knee {args.knee:g} (cycling wear x{1 + args.knee:g} at 80% SoH)" if args.knee else "")
         + (", fleet starts at mixed ages" if args.mixed_age else ", fleet starts all new"))
    emit()
    emit("## Route table (from the per-second simulator, v0 synthetic traces, pack at 25 C)")
    emit()
    emit("| route | life used per year if driven daily: SoH 100% / 90% / 80% | can do it down to SoH |")
    emit("|---|---|---|")
    for job in ("hard", "medium", "easy", "rest"):
        rates = " / ".join(f"{damage(job, s)*365:.3f}" for s in (1.0, 0.9, 0.8))
        lim = next((s / 100 for s in range(100, 59, -1) if not feasible(job, s / 100)), None)
        emit(f"| {job} | {rates} | {'any' if lim is None else f'{lim + 0.01:.2f}'} |")
    emit()

    policies = ["fixed", "ring", "steer_sync", "steer_stagger"]
    agg = {}
    first_seed_fleets = {}
    for pol in policies:
        rows = []
        for seed in range(args.seeds):
            fl = Fleet(N_VEHICLES, JOBS, damage, feasible, policy=pol, seed=seed,
                       shop_per_day=args.shop, mixed_age=args.mixed_age).run(days)
            rows.append(fl.summary(days, PACK_COST, LABOR, FAIL_COST))
            if seed == 0:
                first_seed_fleets[pol] = fl
        keys = rows[0].keys()
        agg[pol] = {k: (sum(r[k] for r in rows if r[k] is not None) /
                        max(1, sum(1 for r in rows if r[k] is not None))) for k in keys}

    best = min(a["cost_per_year"] for a in agg.values())
    emit("## Fleet results (mean over seeds)")
    emit()
    emit("| policy | pack replacements | first replacement (yr) | mean pack life (yr) "
         "| pack life used per year | biggest wave (replacements in 30 days) | routes failed "
         "| **cost $/yr** |")
    emit("|---|---|---|---|---|---|---|---|")
    for pol in policies:
        a = agg[pol]
        tot = f"**{a['cost_per_year']:,.0f}**" if a["cost_per_year"] == best else f"{a['cost_per_year']:,.0f}"
        emit(f"| {pol} | {a['replacements']:.1f} | {a['first_replacement_yr']:.1f} | {a['mean_life_yr']:.1f} "
             f"| {a['life_used_per_year']:.2f} | {a['wave']:.1f} | {a['failed_jobs']:.1f} | {tot} |")
    emit()
    emit("## Replacement timeline, seed 0 (year of each replacement)")
    emit()
    for pol in policies:
        yrs = sorted(d / 365.0 for d, _, _ in first_seed_fleets[pol].replacements)
        emit(f"- **{pol}**: " + ", ".join(f"{y:.1f}" for y in yrs))
    emit()
    emit("## Days each vehicle spent on the hard route, seed 0")
    emit()
    for pol in policies:
        hd = first_seed_fleets[pol].job_days["hard"]
        emit(f"- **{pol}**: min {min(hd)}, max {max(hd)} (of {days} days)")

    if args.out:
        with open(args.out, "w") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
