#!/usr/bin/env python3
"""Experiment 2: LFP + LTO pool vs an LFP-only pool of equal cost.

This is the v0 setting (bulk LFP + LTO sprinters), applied to frequency
regulation. It tests the literal cadence idea: roles rotating through the
whole pool, so LTO units take turns as anchors and LFP units take turns
as sprinters. That is compared with rotation that stays inside each class.

Pools (both about $120k at v0's cost basis, LFP $100/kWh, LTO $500/kWh):
  LFP-only:  15 x 80 kWh / 160 kW
  mixed:     10 x 70 kWh / 140 kW LFP  +  5 x 20 kWh / 200 kW LTO
             LTO: 20,000 cycles to EOL, ~10C rating, 25-year calendar life

Predictions, written before the first run:
  H1. Mixed with fixed roles (LTO sprint, LFP anchor/mediate) beats
      LFP-only on LFP wear, because the LFP stops seeing fast reversals.
  H2. Rotating across classes (LTO anchoring, LFP sprinting) loses to fixed
      roles: it gives each class the job it is worst at, part of the time.
  H3. Rotating within the LFP class evens out LFP life at small cost.
  H4. On replacement cost per year, mixed beats LFP-only only if H1's gain
      outweighs the LTO's price premium.

Results vs predictions (5-day run + sweeps, see experiments/results/):
  H1 wrong: fixed roles cost more per year than LFP-only, because splitting
     the LFP into anchors and mediators concentrates load and creates
     internal circulation. Even the textbook hybrid (all LFP share, LTO
     takes the fast band; experiments/hess_check.py) loses to LFP-only.
  H2 confirmed: rotation across classes was the worst mixed policy.
  H3 not separable here: within-class rotation changed little.
  H4: LFP-only is cheaper in every cell of the sweep. At $500/kWh the LTO
     premium buys less relief than 50% more LFP.

Run:  python3 experiments/freq_reg_hetero.py [--days 5] [--seed 1]
"""

import argparse
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cadence.policies import RolePolicy, Share  # noqa: E402
from cadence.signals import droop_response, synthetic_frequency  # noqa: E402
from cadence.units import BatteryUnit  # noqa: E402
from freq_reg import KS, P_RATED_KW, life_table, ops_table, run_case  # noqa: E402

LFP_COST, LTO_COST = 100.0, 500.0   # $/kWh, v0 cost basis


LFP_GAMMA = 0.10   # C-rate wear sensitivity of LFP (set from CLI)


def lfp(name, kwh, kw, rng):
    u = BatteryUnit(name, capacity_kwh=kwh * (1 + rng.uniform(-.05, .05)), p_max_kw=kw,
                    crate_gamma=LFP_GAMMA,
                    r_cell=0.02 * (1 + rng.uniform(-.15, .15)),
                    aging_mult=1 + rng.uniform(-.1, .1))
    u.kind, u.cost = "LFP", kwh * LFP_COST
    return u


def lto(name, rng):
    u = BatteryUnit(name, capacity_kwh=20.0 * (1 + rng.uniform(-.05, .05)), p_max_kw=200.0,
                    r_cell=0.02 * (1 + rng.uniform(-.15, .15)),
                    cycles_to_eol=20000.0, crate_gamma=0.01, calendar_years=25.0,
                    aging_mult=1 + rng.uniform(-.1, .1))
    u.kind, u.cost = "LTO", 20.0 * LTO_COST
    return u


def lfp_only(seed):
    rng = random.Random(seed)
    return [lfp(f"L{i:02d}", 80.0, 160.0, rng) for i in range(15)]


def mixed(seed):
    rng = random.Random(seed)
    return [lfp(f"L{i:02d}", 70.0, 140.0, rng) for i in range(10)] + \
           [lto(f"T{i:02d}", rng) for i in range(5)]


INITIAL = ["anchor"] * 7 + ["mediator"] * 3 + ["sprinter"] * 5
GROUPS = ["LFP"] * 10 + ["LTO"] * 5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=5.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--rotate-h", type=float, default=2.0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--lfp-gamma", type=float, default=0.10,
                    help="LFP C-rate wear sensitivity (extra wear per EFC = gamma * C^2)")
    ap.add_argument("--p-rated", type=float, default=P_RATED_KW, help="service power, kW")
    ap.add_argument("--only", default=None, help="comma list of case labels to run")
    args = ap.parse_args()
    args.identical = False
    global LFP_GAMMA
    LFP_GAMMA = args.lfp_gamma

    dt = 1.0
    demand = droop_response(synthetic_frequency(args.days * 86400, dt, seed=args.seed), args.p_rated)
    rot = args.rotate_h * 3600

    def role(mode, groups=None):
        return lambda units: RolePolicy(units, dt, counts=(7, 3, 5), mode=mode, initial=INITIAL,
                                        groups=groups, rotate_every_s=rot)

    cases = [
        ("LFP-only, share", lambda units: Share(units, dt), lambda: lfp_only(args.seed)),
        ("mixed, share", lambda units: Share(units, dt), lambda: mixed(args.seed)),
        ("mixed, fixed roles", role("fixed"), lambda: mixed(args.seed)),
        ("mixed, ring within class", role("ring", GROUPS), lambda: mixed(args.seed)),
        ("mixed, ring across classes", role("ring"), lambda: mixed(args.seed)),
        ("mixed, steer within class", role("steer", GROUPS), lambda: mixed(args.seed)),
    ]
    if args.only:
        keep = [x.strip() for x in args.only.split(",")]
        cases = [c for c in cases if c[0] in keep]
    res = [run_case(lbl, pol, demand, dt, args, make_pool=pool) for lbl, pol, pool in cases]

    lines = []

    def emit(s=""):
        print(s)
        lines.append(s)

    emit(f"# LFP + LTO vs LFP-only (equal cost): {args.days:g} days, seed {args.seed}, "
         f"rotation every {args.rotate_h:g} h, service {args.p_rated:g} kW, LFP gamma {args.lfp_gamma:g}")
    emit()
    emit("Signal is SYNTHETIC (see cadence/signals.py). Mixed pool: anchors 7 LFP, "
         "mediators 3 LFP, sprinters 5 LTO at start.")
    emit()
    emit("| policy | replacement cost $/year (k=1.3) |")
    emit("|---|---|")
    for r in res:
        emit(f"| {r['label']} | {r['cost_per_year']:,.0f} |")
    emit()
    emit("Projected years to end of life (mean / first unit / spread), all units:")
    emit()
    life_table(res, emit)
    emit()
    ops_table(res, emit)
    if args.out:
        with open(args.out, "w") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
