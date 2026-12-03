#!/usr/bin/env python3
"""Textbook hybrid (HESS) control on the mixed pool: LTO takes the fast
band, all 10 LFP share everything else (no anchor/mediator split).
Sweeps the sprinter band edge tau_fast. Compares with LFP-only sharing.

Run:  python3 experiments/hess_check.py [--days 1]
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import freq_reg_hetero as H  # noqa: E402
from cadence.policies import RolePolicy, Share  # noqa: E402
from cadence.signals import droop_response, synthetic_frequency  # noqa: E402
from freq_reg import run_case  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    args.identical = False
    dt = 1.0
    df = synthetic_frequency(args.days * 86400, dt, seed=args.seed)
    init = ["anchor"] * 10 + ["sprinter"] * 5
    lines = [f"# Textbook hybrid vs LFP-only, replacement cost $/year (k=1.3), {args.days:g} day(s), SYNTHETIC signal",
             "",
             "| LFP gamma | service kW | LFP-only share | hybrid tau=10 s | hybrid tau=60 s | hybrid tau=300 s | hybrid unserved kWh (tau=300) |",
             "|---|---|---|---|---|---|---|"]
    print("\n".join(lines))
    for g in (0.1, 1.0, 3.0):
        H.LFP_GAMMA = g
        for p in (1000.0, 2000.0):
            demand = droop_response(df, p)
            res = [run_case("LFP-only", lambda u: Share(u, dt), demand, dt, args,
                            make_pool=lambda: H.lfp_only(args.seed))]
            for tau in (10.0, 60.0, 300.0):
                res.append(run_case(
                    f"hybrid {tau:g}",
                    lambda u, t=tau: RolePolicy(u, dt, counts=(10, 0, 5), mode="fixed",
                                                initial=init, tau_fast=t, tau_slow=t * 10),
                    demand, dt, args, make_pool=lambda: H.mixed(args.seed)))
            best = min(r["cost_per_year"] for r in res)
            cells = [(f"**{r['cost_per_year']:,.0f}**" if r["cost_per_year"] == best
                      else f"{r['cost_per_year']:,.0f}") for r in res]
            row = f"| {g:g} | {p:g} | " + " | ".join(cells) + f" | {res[-1]['unserved']:.0f} |"
            print(row)
            lines.append(row)
    if args.out:
        with open(args.out, "w") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
