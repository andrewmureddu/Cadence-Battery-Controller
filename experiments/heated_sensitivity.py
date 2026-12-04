#!/usr/bin/env python3
"""Sensitivity check for experiment 4: does whole-pack heating still beat a
heated group if the group is larger, or the setpoints differ?
Mountain route, cold soak, LFP-only pool, 3 days.

Run:  python3 experiments/heated_sensitivity.py
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import vehicle_heated_mediators as V  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--route", default="mountain")
ap.add_argument("--out", default=None)
args = ap.parse_args()
run_args = argparse.Namespace(hours=6.0, seed=1, rotate_h=1.0, days=3)
trace = V.load_trace(args.route)


def group(n, setpoint, rot=True):
    kw = dict(V.G_LFP, initial=["anchor"] * (15 - n) + ["mediator"] * n, setpoint=setpoint)
    if rot:
        kw.update(V.ROT)
    return kw


cases = [
    ("whole pack @ 5 C", dict(arch="single", heat="pack", setpoint=5.0, heatable=V.L15), 0, 0, 0),
    ("whole pack @ 10 C (main run)", dict(arch="single", heat="pack", setpoint=10.0, heatable=V.L15), 0, 0, 0),
    ("whole pack @ 15 C", dict(arch="single", heat="pack", setpoint=15.0, heatable=V.L15), 0, 0, 0),
    ("group of 3 @ 20 C, rotating + overflow (main run)", group(3, 20.0), 40, 15, 15),
    ("group of 5 @ 15 C, rotating + overflow", group(5, 15.0), 40, 15, 15),
    ("group of 5 @ 20 C, rotating + overflow", group(5, 20.0), 40, 15, 15),
]
lines = [f"# Heating sensitivity: {args.route}, cold soak, LFP-only, 3 days", "",
         "| variant | braking captured | road heat kWh/day | LFP life mean / first (yr) | total $/yr |",
         "|---|---|---|---|---|"]
print("\n".join(lines))
for label, kw, ckw, sw, sep in cases:
    r = V.run_case(label, V.lfp_only, kw, ckw, sw, sep, trace, False, run_args)
    row = (f"| {label} | {r['regen']:.0f}% | {r['road_heat']:.1f} | "
           f"{r['lfp_mean']:.1f} / {r['lfp_first']:.1f} | {r['total']:,.0f} |")
    print(row, flush=True)
    lines.append(row)
if args.out:
    with open(args.out, "w") as f:
        f.write("\n".join(lines) + "\n")
