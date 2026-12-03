#!/usr/bin/env python3
"""When does LFP + LTO beat LFP-only at equal cost?

Sweeps the LFP's C-rate wear sensitivity (gamma: extra wear per equivalent
full cycle = gamma * C-rate^2) and the service power. Reports replacement
cost per year (k = 1.3). Lower is better.

Run:  python3 experiments/sweep_hetero.py [--days 1]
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
    dt, rot = 1.0, 2 * 3600
    df = synthetic_frequency(args.days * 86400, dt, seed=args.seed)

    def role(mode, groups=None):
        return lambda units: RolePolicy(units, dt, counts=(7, 3, 5), mode=mode,
                                        initial=H.INITIAL, groups=groups, rotate_every_s=rot)

    cases = [
        ("LFP-only share", lambda u: Share(u, dt), H.lfp_only),
        ("mixed share", lambda u: Share(u, dt), H.mixed),
        ("mixed fixed roles", role("fixed"), H.mixed),
        ("mixed ring within class", role("ring", H.GROUPS), H.mixed),
        ("mixed ring across classes", role("ring"), H.mixed),
    ]
    lines = [f"# Replacement cost $/year (k=1.3), {args.days:g} day(s), seed {args.seed}, SYNTHETIC signal",
             "",
             "| LFP gamma | service kW | " + " | ".join(c[0] for c in cases) + " | unserved kWh (mixed share / fixed) |",
             "|---|---|" + "---|" * len(cases) + "---|"]
    print("\n".join(lines))
    for g in (0.1, 1.0, 3.0):
        H.LFP_GAMMA = g
        for p in (1000.0, 2000.0):
            demand = droop_response(df, p)
            res = [run_case(lbl, pol, demand, dt, args,
                            make_pool=(lambda f=pool: f(args.seed))) for lbl, pol, pool in cases]
            best = min(r["cost_per_year"] for r in res)
            cells = [(f"**{r['cost_per_year']:,.0f}**" if r["cost_per_year"] == best
                      else f"{r['cost_per_year']:,.0f}") for r in res]
            row = (f"| {g:g} | {p:g} | " + " | ".join(cells) +
                   f" | {res[1]['unserved']:.0f} / {res[2]['unserved']:.0f} |")
            print(row)
            lines.append(row)
    if args.out:
        with open(args.out, "w") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
