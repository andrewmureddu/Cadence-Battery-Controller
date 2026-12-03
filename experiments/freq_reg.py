#!/usr/bin/env python3
"""Experiment 1: grid frequency regulation with a 15-unit battery pool.

Question: does rotating anchor / mediator / sprinter roles through the pool
beat a conventional shared pack, and under which wear physics?

Setup (all policies see the same signal and the same units):
  - 15 LFP-like units, 70 kWh / 140 kW each (1.05 MWh, 2.1 MW pool)
  - 1 MW droop response to a SYNTHETIC frequency signal (see signals.py)
  - +/-5% capacity, +/-15% resistance, +/-10% aging-rate spread (fixed seed)
  - wear = rainflow cycle depth^k + C-rate stress + calendar, Arrhenius
  - k (cycle-depth exponent) swept over 1.0 / 1.3 / 2.0

Predictions, written before the first run:
  P1. Share has the lowest total wear when k > 1 (lever 1: convex -> share).
  P2. Fixed roles are worst on pool life: one role group wears fastest and
      sets the first end of life.
  P3. Ring rotation evens out life across units, but its mean life sits
      between share and fixed; the gap to share grows with k.
  P4. Steered rotation narrows the life spread further than ring rotation,
      because it compensates the hidden aging-rate spread.
  P5. At k = 1.0 (pure throughput wear) role policies and share are close.

Results vs predictions (5-day run, see experiments/results/):
  P1 confirmed, and stronger than expected: share wins at every k,
     including k = 1.0, because the role split makes energy circulate
     between units inside the pool (extra throughput and losses).
  P2 confirmed. P3 partly: mean life is below share at every k.
  P4 confirmed. P5 wrong: see P1 (circulation).

Run:  python3 experiments/freq_reg.py [--days 2] [--seed 1]
"""

import argparse
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from cadence.policies import RolePolicy, Share, size_roles  # noqa: E402
from cadence.signals import droop_response, synthetic_frequency  # noqa: E402
from cadence.sim import run  # noqa: E402
from cadence.units import BatteryUnit  # noqa: E402

KS = (1.0, 1.3, 2.0)
N_UNITS = 15
P_RATED_KW = 1000.0


def build_pool(seed, spread=True):
    rng = random.Random(seed)
    units = []
    for i in range(N_UNITS):
        f = (lambda w: 1 + rng.uniform(-w, w)) if spread else (lambda w: 1.0)
        units.append(BatteryUnit(
            f"u{i:02d}",
            capacity_kwh=70.0 * f(0.05),
            r_cell=0.02 * f(0.15),
            aging_mult=f(0.10),
        ))
    return units


def summarize(units, info, k):
    years = info["seconds"] / (365.0 * 86400.0)
    lives = [years / u.damage(k) for u in units]
    mean = sum(lives) / len(lives)
    return {
        "mean": mean,
        "first": min(lives),
        "spread": (max(lives) - min(lives)) / mean,
    }


def run_case(label, make_policy, demand, dt, args, make_pool=None):
    units = (make_pool or (lambda: build_pool(args.seed, spread=not args.identical)))()
    pol = make_policy(units)
    t0 = time.time()
    info = run(units, pol, demand, dt)
    through = sum(u.throughput_kwh for u in units)
    served = sum(abs(p) for p in demand) * dt / 3600.0
    loss = sum(u.loss_kwh for u in units)
    wear13 = [(u.d_cycle(1.3), u.d_crate, u.d_cal) for u in units]
    tot = [sum(x) for x in zip(*wear13)]
    print(f"  ran {label} in {time.time() - t0:.0f}s", file=sys.stderr)
    years = info["seconds"] / (365.0 * 86400.0)
    cost_per_year = sum(getattr(u, "cost", 0.0) * u.damage(1.3) / years for u in units)
    return {
        "label": label,
        "cost_per_year": cost_per_year,
        "by_k": {k: summarize(units, info, k) for k in KS},
        "efc_day": sum(u.efc() for u in units) / len(units) / args.days,
        "loss_pct": 100 * loss / max(served, 1e-9),
        "circ_pct": 100 * info["circulation_kwh"] / max(served, 1e-9),
        "unserved": info["unserved_kwh"],
        "realloc": 100 * info["realloc_frac"],
        "tmax": max(u.temp_max for u in units),
        "split": [100 * x / sum(tot) for x in tot],
        "through_ratio": through / max(served, 1e-9),
    }


def life_table(results, emit):
    emit("| policy | " + " | ".join(f"k={k}: mean / first / spread" for k in KS) + " |")
    emit("|---|" + "---|" * len(KS))
    for r in results:
        cells = []
        for k in KS:
            s = r["by_k"][k]
            cells.append(f"{s['mean']:.1f} / {s['first']:.1f} / {100*s['spread']:.0f}%")
        emit(f"| {r['label']} | " + " | ".join(cells) + " |")


def ops_table(results, emit):
    emit("| policy | unit throughput / demand | internal circulation % | losses % of demand "
         "| unserved kWh | steps reallocated | max temp C | wear split cycle/C-rate/cal (k=1.3) |")
    emit("|---|---|---|---|---|---|---|---|")
    for r in results:
        sp = "/".join(f"{x:.0f}" for x in r["split"])
        emit(f"| {r['label']} | {r['through_ratio']:.2f}x | {r['circ_pct']:.1f} | {r['loss_pct']:.2f} "
             f"| {r['unserved']:.1f} | {r['realloc']:.1f}% | {r['tmax']:.1f} | {sp} % |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=5.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--rotate-h", type=float, default=2.0)
    ap.add_argument("--identical", action="store_true", help="no unit-to-unit spread")
    ap.add_argument("--out", default=None, help="write markdown results here")
    args = ap.parse_args()

    dt = 1.0
    df = synthetic_frequency(args.days * 86400, dt, seed=args.seed)
    demand = droop_response(df, P_RATED_KW)
    e_pos = sum(p for p in demand if p > 0) * dt / 3600
    e_neg = -sum(p for p in demand if p < 0) * dt / 3600
    counts, need, feasible = size_roles(demand, dt, N_UNITS, 70.0, 140.0)
    rot = args.rotate_h * 3600

    lines = []

    def emit(s=""):
        print(s)
        lines.append(s)

    emit(f"# Frequency regulation: {args.days:g} days, seed {args.seed}, "
         f"rotation every {args.rotate_h:g} h{', identical units' if args.identical else ''}")
    emit()
    emit("Signal is SYNTHETIC (see cadence/signals.py), not measured grid data.")
    emit()
    emit(f"- Demand: {e_pos/args.days:.0f} kWh/day delivered, {e_neg/args.days:.0f} kWh/day absorbed")
    emit(f"- Units each role needs (anchor / mediator / sprinter): "
         f"{need[0]:.1f} / {need[1]:.1f} / {need[2]:.1f} = {sum(need):.1f} units, "
         f"pool has {N_UNITS} -> {'fits' if feasible else 'does NOT fit'}; "
         f"counts used: {counts[0]}-{counts[1]}-{counts[2]}")
    emit()

    def role(mode, c, soft=1.0):
        return lambda units: RolePolicy(units, dt, counts=c, mode=mode,
                                        rotate_every_s=rot, soft=soft)

    part_a = [
        ("share", lambda units: Share(units, dt)),
        ("share, steered", lambda units: Share(units, dt, steer=True, every_s=rot)),
        (f"fixed {counts[0]}-{counts[1]}-{counts[2]}", role("fixed", counts)),
        (f"ring {counts[0]}-{counts[1]}-{counts[2]}", role("ring", counts)),
        (f"steer {counts[0]}-{counts[1]}-{counts[2]}", role("steer", counts)),
        ("ring 4-4-7 (~2:2:3)", role("ring", (4, 4, 7))),
    ]
    res_a = [run_case(lbl, mk, demand, dt, args) for lbl, mk in part_a]
    emit("## A. Policies (hard roles)")
    emit()
    emit("Projected years to end of life (mean / first unit / spread across units):")
    emit()
    life_table(res_a, emit)
    emit()
    ops_table(res_a, emit)
    emit()

    res_b = [run_case(f"ring, soft = {lam:g}", role("ring", counts, lam), demand, dt, args)
             for lam in (0.0, 0.1, 0.25, 0.5, 1.0)]
    emit("## B. From sharing (soft = 0) to hard roles (soft = 1), ring rotation")
    emit()
    life_table(res_b, emit)
    emit()
    ops_table(res_b, emit)

    if args.out:
        with open(args.out, "w") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
