#!/usr/bin/env python3
"""Numerical checks of the napkin math in docs/napkin.md.

Pure Python, no dependencies. Run:  python3 sim/napkin_checks.py

Each check is a toy model, not a domain simulation. The goal is to confirm
that the closed-form results in the napkin doc hold, and to see their shape.
"""

import csv
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
V0 = os.path.join(HERE, "..", "archive", "v0-battery-sketch")


def header(title):
    print()
    print("=" * 72)
    print(title)
    print("=" * 72)


# ---------------------------------------------------------------------------
# Check 1: share vs rotate, and the staging rule n*
# ---------------------------------------------------------------------------
# Wear rate of one active unit carrying load u:  w(u) = w0 + a * u**k
# (w0 = fixed cost of being engaged; a*u**k = load-dependent wear).
# Carrying total load P on n identical active units:
#     W(n) = n*w0 + a * P**k * n**(1-k)
# Closed-form optimum (k > 1):  n* = P * ((k-1)*a/w0) ** (1/k)

def total_wear(n, P, w0, a, k):
    return n * w0 + a * P**k * n ** (1 - k)


def n_star(P, w0, a, k):
    return P * ((k - 1) * a / w0) ** (1 / k)


def check_staging():
    header("1. Share vs rotate: wear of carrying load P on n of N units")
    N, P, a = 8, 4.0, 1.0
    cases = [
        ("convex, no fixed cost  (k=2, w0=0)", 2.0, 0.0),
        ("linear + fixed cost    (k=1, w0=1)", 1.0, 1.0),
        ("convex + fixed cost    (k=2, w0=1)", 2.0, 1.0),
        ("convex + big fixed     (k=2, w0=4)", 2.0, 4.0),
    ]
    print(f"N={N} units available, total load P={P}, a={a}")
    print(f"{'case':38s} {'best n':>6s} {'n* formula':>10s} {'rotate(n=1)':>11s} {'share(n=N)':>10s}")
    for name, k, w0 in cases:
        wears = {n: total_wear(n, P, w0, a, k) for n in range(1, N + 1)}
        best = min(wears, key=wears.get)
        if k > 1 and w0 > 0:
            ns = f"{n_star(P, w0, a, k):.2f}"
        elif k > 1:
            ns = "inf (=N)"
        else:
            ns = "0 (=1)"
        print(f"{name:38s} {best:6d} {ns:>10s} {wears[1]:11.2f} {wears[N]:10.2f}")
    print("-> convex wear favors sharing, fixed engagement cost favors")
    print("   concentrating on few units; n* interpolates and scales with P.")


# ---------------------------------------------------------------------------
# Check 2: band split (bulk = low-pass, sprinter = residual)
# ---------------------------------------------------------------------------
# Bulk follows first-order low-pass Pbar with time constant tau.
# Sprinter carries P - Pbar. Because d(Pbar)/dt = (P - Pbar)/tau, the
# sprinter's stored energy is E_s(t) = tau * (Pbar(t) - Pbar(0)):
# it re-centers itself ("alignment for free") and its required size is
#     E_s,size ~= tau * (max Pbar - min Pbar)
# Bulk throughput suppression is bounded by the demand's recirculation:
#     S <= (E+ + E-) / |E+ - E-|

def band_split(P, dt, tau):
    # Warm start at the profile mean, so the sprinter is not forced to
    # cover a start-up transient that a real controller would not see.
    pbar = sum(P) / len(P)
    es = 0.0
    es_min = es_max = 0.0
    bulk_thru = 0.0
    bulk_sq = 0.0
    bulk_peak = 0.0
    pbar_min = pbar_max = pbar
    for p in P:
        if tau > 0:
            pbar += (p - pbar) * dt / tau
        else:
            pbar = p
        ps = p - pbar
        es += ps * dt  # energy drawn from sprinter (J); sign: + = discharged
        es_min, es_max = min(es_min, es), max(es_max, es)
        pbar_min, pbar_max = min(pbar_min, pbar), max(pbar_max, pbar)
        bulk_thru += abs(pbar) * dt
        bulk_sq += pbar * pbar * dt
        bulk_peak = max(bulk_peak, abs(pbar))
    T = len(P) * dt
    # Fair accounting: whatever net energy the sprinter ends up owing
    # (or holding) must eventually pass through the bulk as well.
    repay = abs(es)
    return {
        "bulk_thru_kWh": (bulk_thru + repay) / 3.6e6,
        "bulk_rms_kW": math.sqrt(bulk_sq / T) / 1e3,
        "bulk_peak_kW": bulk_peak / 1e3,
        "sprinter_kWh": (es_max - es_min) / 3.6e6,
        "formula_kWh": tau * (pbar_max - pbar_min) / 3.6e6,
    }


def demand_stats(P, dt):
    e_pos = sum(p for p in P if p > 0) * dt / 3.6e6
    e_neg = -sum(p for p in P if p < 0) * dt / 3.6e6
    rms = math.sqrt(sum(p * p for p in P) / len(P)) / 1e3
    peak = max(abs(p) for p in P) / 1e3
    return e_pos, e_neg, rms, peak


def synthetic_stop_go(seconds=3600, dt=0.5, seed=1):
    """60 s stop-go cycle: accel, cruise, brake, stop, with noise (W)."""
    rng = random.Random(seed)
    out = []
    for i in range(int(seconds / dt)):
        t = (i * dt) % 60
        if t < 15:
            p = 30e3
        elif t < 40:
            p = 8e3
        elif t < 50:
            p = -20e3
        else:
            p = 0.0
        out.append(p + rng.gauss(0, 2e3))
    return out, dt


def load_v0_drive(name):
    path = os.path.join(V0, name)
    with open(path) as f:
        rows = list(csv.DictReader(f))
    dt = float(rows[1]["time_s"]) - float(rows[0]["time_s"])
    return [float(r["P_drive_W"]) for r in rows], dt


def check_band_split():
    header("2. Band split: what the bulk sees vs sprinter size (tau sweep)")
    profiles = [("synthetic stop-go, 60 min", *synthetic_stop_go())]
    for fname, label in [
        ("stress_urban_heatwave_42C_45min_LFP_LTO.csv", "v0 urban drive trace, 45 min"),
        ("stress_mountain_hot_35C_60min_LFP_LTO.csv", "v0 mountain drive trace, 60 min"),
    ]:
        try:
            profiles.append((label, *load_v0_drive(fname)))
        except FileNotFoundError:
            pass

    for label, P, dt in profiles:
        e_pos, e_neg, rms, peak = demand_stats(P, dt)
        gross = e_pos + e_neg
        net = abs(e_pos - e_neg)
        bound = gross / net if net > 0 else float("inf")
        print(f"\n{label}")
        print(f"  demand: E+={e_pos:.2f} kWh  E-={e_neg:.2f} kWh  peak={peak:.1f} kW  rms={rms:.1f} kW")
        print(f"  recirculation bound on bulk throughput suppression: S_max = {bound:.2f}x")
        print(f"  {'tau[s]':>7s} {'S (thru)':>9s} {'peak kW':>8s} {'heat (rms^2)':>12s} {'sprinter kWh':>12s} {'formula':>8s}")
        for tau in [0, 10, 30, 60, 180, 600]:
            r = band_split(P, dt, tau)
            S = gross / r["bulk_thru_kWh"]
            heat = (rms / r["bulk_rms_kW"]) ** 2 if r["bulk_rms_kW"] > 0 else float("inf")
            print(f"  {tau:7d} {S:8.2f}x {r['bulk_peak_kW']:8.1f} {heat:11.1f}x {r['sprinter_kWh']:12.3f} {r['formula_kWh']:8.3f}")
    print("\n-> suppression rises with tau but saturates at S_max, set by the")
    print("   demand itself; sprinter size grows ~ tau * range(Pbar).")


# ---------------------------------------------------------------------------
# Check 3: health steering (the slow "cadence" loop)
# ---------------------------------------------------------------------------
# N interchangeable units, each with a hidden wear multiplier m_i
# (manufacturing spread). Each epoch, demand needs H units in a hard role
# (wear rate r_hard) and the rest in an easy role (r_easy).
# Steering rule: give hard roles to units with the highest required wear
# rate  h_i / (T_i - t)  toward their target end-of-life T_i.
# All T_i equal -> synchronize. Spread T_i -> stagger. Same rule.

def run_steering(policy, N=6, H=2, r_hard=3.0, r_easy=1.0, spread=0.15,
                 targets=None, seed=7, dh=1e-3):
    rng = random.Random(seed)
    m = [1 + rng.uniform(-spread, spread) for _ in range(N)]
    h = [1.0] * N
    eol = [None] * N
    t = 0
    while any(e is None for e in eol) and t < 10**6:
        alive = [i for i in range(N) if eol[i] is None]
        if policy == "fixed":
            hard = alive[:H]
        elif policy == "round_robin":
            hard = [alive[(t + j) % len(alive)] for j in range(min(H, len(alive)))]
        elif policy == "steer":
            def need(i):
                remaining = targets[i] - t if targets else 1.0
                return h[i] / max(remaining, 1.0)
            hard = sorted(alive, key=need, reverse=True)[:H]
        else:
            raise ValueError(policy)
        for i in alive:
            r = r_hard if i in hard else r_easy
            h[i] -= dh * r * m[i]
            if h[i] <= 0:
                eol[i] = t
        t += 1
    return eol


def check_steering():
    header("3. Health steering: when do units reach end of life?")
    N, H, r_hard, r_easy = 6, 2, 3.0, 1.0
    mean_rate = (H * r_hard + (N - H) * r_easy) / N
    T_sync = int(1 / (1e-3 * mean_rate))
    stagger = [int(T_sync * f) for f in (0.70, 0.82, 0.94, 1.06, 1.18, 1.30)]
    print(f"{N} units, {H} hard-role slots/epoch, +/-15% unit-to-unit wear spread")
    print(f"{'policy':24s} {'first EOL':>9s} {'last EOL':>9s} {'spread':>7s}   EOL epochs")
    for label, pol, tg in [
        ("fixed assignment", "fixed", None),
        ("round robin", "round_robin", None),
        ("steer -> synchronize", "steer", [T_sync] * N),
        ("steer -> stagger", "steer", stagger),
    ]:
        eol = run_steering(pol, N=N, H=H, r_hard=r_hard, r_easy=r_easy, targets=tg)
        print(f"{label:24s} {min(eol):9d} {max(eol):9d} {max(eol)-min(eol):7d}   {sorted(eol)}")
    print(f"  (stagger targets were {stagger}; note: after units die, the hard")
    print("   role load is still shared among survivors in this toy)")
    print("-> rotation alone leaves the hidden spread; steering on measured")
    print("   health removes it, or shapes it into a deliberate schedule.")


if __name__ == "__main__":
    check_staging()
    check_band_split()
    check_steering()
