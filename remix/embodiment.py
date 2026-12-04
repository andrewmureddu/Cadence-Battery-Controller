"""
The rederived Cadence Principle, built as a battery controller and run on
this repository's own duty traces (the four stress_*.csv files).

    python3 embodiment.py      # writes figures/*.png and prints the tables

What is modelled
  * Load: drive + HVAC (+ chiller) power from the four CSVs, averaged to 1 Hz
    and joined into one 3.25-hour run. A duty day is two runs with a top-up
    to 90 % between them: 6.5 duty-hours a day, 300 days a year.
  * Roles as timescales:
      bulk       carries the low-pass of the load (time constant tau_b)
      alignment  a slow loop (tau_a) that walks the sprinters back to
                 mid-SoC by nudging the bulk command
      sprinters  carry the remainder: the fast part of the load
  * Sprinter converters cost a fixed loss whenever they are on, so the
    controller runs only as many as the moment needs (phase shedding), and
    chooses *which* ones by state of charge, which rotates the duty.
  * Ageing (illustrative, Miner sum): rainflow cycles weighted DoD**k / N100,
    times a C-rate penalty, plus calendar ageing. Parameters are round
    numbers in the usual published ranges, not fits to any product.

The experiments in this file are isothermal at 25 °C. simulate() also takes
an optional thermal model (self-heating, cooling, Arrhenius ageing) and an
amplitude split (cap_c); thermal.py runs those.

What is not modelled: cell-level spread inside a module, resistance that
changes with temperature or age, chemistry-specific fade shapes.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).parent
REPO = HERE.parent
OUT = HERE / "figures"
OUT.mkdir(exist_ok=True)

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    "#257de0", "#f47230", "#00b894", "#f2a600",
    "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
plt.rcParams.update({
    "figure.dpi": 100, "savefig.dpi": 200, "font.size": 10,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titlesize": 11, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "xtick.color": INK2, "ytick.color": INK2, "lines.linewidth": 2,
    "legend.frameon": False, "legend.fontsize": 9,
})


def save(fig, name):
    fig.savefig(OUT / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"  wrote figures/{name}")


# ------------------------------------------------------------- chemistry ---
@dataclass(frozen=True)
class Chem:
    name: str
    N100: float        # equivalent full cycles to end of life at 100 % DoD
    k: float           # DoD exponent: cycles to EOL ∝ DoD**-k
    C0: float          # C-rate above which cycling hurts more
    alpha: float       # extra damage per 1C above C0
    cal_years: float   # calendar life with no cycling
    usd_per_kwh: float
    chg_c: float       # max charge C-rate (warm)
    dis_c: float       # max discharge C-rate
    # thermal model (used only when simulate(..., thermal=...) is called)
    eps1: float = 0.0       # resistive loss as a fraction of power at 1C
    cth: float = 0.0        # heat capacity, J/K per kWh of module
    ea_cyc: float = 0.0     # Arrhenius activation energy, cycling, J/mol
    ea_cal: float = 0.0     # Arrhenius activation energy, calendar, J/mol


# cycle and calendar figures are at 25 °C
LFP = Chem("LFP", N100=4000, k=1.3, C0=1.0, alpha=0.5, cal_years=15,
           usd_per_kwh=100, chg_c=1.0, dis_c=3.0,
           eps1=0.02, cth=8000, ea_cyc=31.7e3, ea_cal=50e3)
LTO = Chem("LTO", N100=15000, k=1.1, C0=4.0, alpha=0.05, cal_years=25,
           usd_per_kwh=500, chg_c=10.0, dis_c=10.0,
           eps1=0.008, cth=14000, ea_cyc=30e3, ea_cal=30e3)
LFP_COLD_CHG_C = 0.3          # LFP charge acceptance near 0 °C (plating limit)
CONTROLS_USD = 2500
RUNS_PER_DAY, DAYS_PER_YEAR = 2, 300
SOC_TOP = 0.90

# per-module DC-DC converter: fixed loss when on + conduction loss
CONV_FIXED_W = 60.0
CONV_R = 1.0e-6               # W of loss per W**2 of throughput
P_OPT = np.sqrt(CONV_FIXED_W / CONV_R)   # most efficient power per converter


# ------------------------------------------------------------------ load ---
def load_trace():
    files = ["stress_mountain_hot_35C_60min_LFP_LTO.csv",
             "stress_urban_heatwave_42C_45min_LFP_LTO.csv",
             "stress_urban_heatwave_42C_45min_activecool_V400.csv",
             "stress_urban_heatwave_42C_45min_activecool_clamped35C.csv"]
    parts = []
    for f in files:
        d = pd.read_csv(REPO / f)
        p = d.P_drive_W + d.P_hvac_W
        if "P_chiller_W" in d:
            p = p + d.P_chiller_W
        p = p.to_numpy()
        parts.append(p[: len(p) // 4 * 4].reshape(-1, 4).mean(axis=1))  # 1 Hz
    return np.concatenate(parts)


# -------------------------------------------------------------- rainflow ---
def rainflow(x):
    """ASTM E1049 rainflow count. Returns (ranges, counts)."""
    x = np.asarray(x, float)
    x = x[np.r_[True, np.diff(x) != 0]]          # drop flat stretches first
    if len(x) < 3:
        if len(x) == 2:
            return np.array([abs(x[1] - x[0])]), np.array([0.5])
        return np.array([]), np.array([])
    d = np.diff(x)
    rev = x[np.r_[True, d[1:] * d[:-1] < 0, True]]   # turning points
    stack, ranges, counts = [], [], []
    for v in rev:
        stack.append(v)
        while len(stack) >= 3:
            X = abs(stack[-1] - stack[-2])
            Y = abs(stack[-2] - stack[-3])
            if X < Y:
                break
            if len(stack) == 3:
                ranges.append(Y); counts.append(0.5)
                stack.pop(0)
            else:
                ranges.append(Y); counts.append(1.0)
                last = stack.pop()
                stack.pop(); stack.pop()
                stack.append(last)
    for a, b in zip(stack[:-1], stack[1:]):
        ranges.append(abs(b - a)); counts.append(0.5)
    return np.array(ranges), np.array(counts)


def arrhenius(temp_c, ea):
    """Ageing-rate multiplier relative to 25 °C."""
    return np.exp(ea / 8.314 * (1 / 298.15 - 1 / (np.asarray(temp_c) + 273.15)))


def cycle_damage(soc, power_w, e_kwh, chem, temp_c=None):
    """Damage (fraction of life) from one run, SoC trace closed to its start.
    C-rate and temperature penalties are throughput-weighted."""
    r, c = rainflow(np.r_[soc, soc[0]])
    dmg = (c * r ** chem.k).sum() / chem.N100
    crate = np.abs(power_w) / (e_kwh * 1e3)
    thr = crate.sum()
    if thr == 0:
        return dmg
    w = crate * (1 + chem.alpha * np.maximum(0, crate - chem.C0))
    if temp_c is not None:
        w = w * arrhenius(temp_c, chem.ea_cyc)
    return dmg * w.sum() / thr


def life_years(dmg_per_run, chem):
    per_year = dmg_per_run * RUNS_PER_DAY * DAYS_PER_YEAR + 1 / chem.cal_years
    return 1 / per_year


def calendar_per_year(temp_duty_c, park_c, chem, dt=1.0):
    """Calendar ageing per year: duty hours at the simulated cell temperature,
    every other hour of the year parked at park_c."""
    duty_s = len(temp_duty_c) * dt
    park_s = 365 * 86400 - DAYS_PER_YEAR * duty_s
    rate = (DAYS_PER_YEAR * (arrhenius(temp_duty_c, chem.ea_cal).sum() * dt)
            + park_s * arrhenius(park_c, chem.ea_cal)) / (365 * 86400)
    return rate / chem.cal_years


# ------------------------------------------------------------ controller ---
def simulate(P, e_bulk, n_spr=5, e_spr=2.0, tau_b=60.0, tau_a=600.0,
             dispatch="rotate", cold=False, thermal=None, cap_c=None):
    """dispatch in {'rotate', 'fixed', 'all'}.

    cap_c=None: split by timescale (bulk takes the low-pass, tau_b).
    cap_c=<C-rate>: split by amplitude (bulk takes everything up to cap_c
        times its energy; sprinters take only the peaks above it).

    thermal=None: one 3.25 h run at 1 Hz, isothermal at 25 °C (B1-B5).
    thermal=dict(amb=<°C per sample of P>, park_c=<°C>,
                 bulk=<cooling>, spr=<cooling>)   with each <cooling> =
                 dict(ua_amb=<W/K per kWh>, ua_cool=<W/K per kWh>,
                      coolant=<°C or None>):
        the day's runs back to back, a lumped thermal mass for the bulk class
        and for each sprinter module, Arrhenius ageing. Every module leaks
        heat to ambient through ua_amb; a liquid loop adds ua_cool to a
        coolant that a chiller holds at `coolant` (or at ambient, if ambient
        is cooler). Results are per *day*.
    """
    dt = 1.0
    runs = RUNS_PER_DAY if thermal else 1
    T1 = len(P)
    T = T1 * runs
    Eb = e_bulk * 3.6e6
    Em = e_spr * 3.6e6
    chg_b = (LFP_COLD_CHG_C if cold else LFP.chg_c) * e_bulk * 1e3
    pmax_m = LTO.dis_c * e_spr * 1e3
    if thermal:
        # converters worth running now counts the cells' own I²R as well
        p_opt = np.sqrt(CONV_FIXED_W / (CONV_R + LTO.eps1 / (e_spr * 1e3)))
        amb = np.asarray(thermal["amb"], float)
        cb, cs = thermal["bulk"], thermal["spr"]
        uaa_b, uac_b = cb["ua_amb"] * e_bulk, cb["ua_cool"] * e_bulk
        uaa_m, uac_m = cs["ua_amb"] * e_spr, cs["ua_cool"] * e_spr
        cth_b, cth_m = LFP.cth * e_bulk, LTO.cth * e_spr
        tb = float(thermal["park_c"])
        tm = np.full(n_spr, tb)
        rec_tb = np.empty(T)
        rec_tm = np.empty((T, n_spr))
        heat_b = heat_m = chill = 0.0
    else:
        p_opt = P_OPT

    y = P[0]
    soc_b = SOC_TOP
    soc_m = np.full(n_spr, 0.5)
    rec_soc_b = np.empty(T)
    rec_pb = np.empty(T)
    rec_soc_m = np.empty((T, n_spr))
    rec_pm = np.zeros((T, n_spr))
    lost_regen = conv_loss = 0.0

    for t in range(T):
        tt = t % T1
        if tt == 0:
            soc_b = SOC_TOP                  # topped up before every run
        y += (P[tt] - y) * dt / tau_b
        if n_spr:
            p_align = (soc_m.mean() - 0.5) * n_spr * Em / tau_a
            # the bulk is never asked for more charge than it can accept:
            # regen beyond that is offered to the sprinters first
            if cap_c is None:
                pb = max(y - p_align, -chg_b)
            else:
                pb = min(max(P[tt] - p_align, -chg_b), cap_c * e_bulk * 1e3)
            need = P[tt] - pb
            # which sprinters are available in this direction
            if need >= 0:
                ok = soc_m > 0.05
                order = np.argsort(-soc_m) if dispatch == "rotate" \
                    else np.arange(n_spr)
            else:
                ok = soc_m < 0.95
                order = np.argsort(soc_m) if dispatch == "rotate" \
                    else np.arange(n_spr)
            order = order[ok[order]]
            if dispatch == "all":
                m = len(order)
            elif abs(need) < 50:
                m = 0
            else:
                m = min(len(order), max(1, int(np.ceil(abs(need) / p_opt))))
            pm = np.zeros(n_spr)
            if m:
                on = order[:m]
                share = need / m
                # power and remaining-energy limits for this step
                if need >= 0:
                    lim = np.minimum(pmax_m, (soc_m[on] - 0.05) * Em / dt)
                    pm[on] = np.minimum(share, lim)
                else:
                    lim = np.minimum(pmax_m, (0.95 - soc_m[on]) * Em / dt)
                    pm[on] = -np.minimum(-share, lim)
            if dispatch == "all":
                conv_loss += (n_spr * CONV_FIXED_W + CONV_R * (pm ** 2).sum()) * dt
            else:
                conv_loss += (m * CONV_FIXED_W + CONV_R * (pm ** 2).sum()) * dt
            pb += need - pm.sum()
            soc_m = soc_m - pm * dt / Em
            rec_pm[t] = pm
        else:
            pb = P[tt]
        if pb < -chg_b:                      # bulk can't take it: friction brake
            lost_regen += (-chg_b - pb) * dt
            pb = -chg_b
        soc_b -= pb * dt / Eb
        rec_soc_b[t], rec_pb[t] = soc_b, pb
        rec_soc_m[t] = soc_m
        if thermal:
            t_amb = amb[tt]
            q_b = LFP.eps1 * pb * pb / (e_bulk * 1e3)
            q_m = LTO.eps1 * rec_pm[t] ** 2 / (e_spr * 1e3) if n_spr else 0.0
            tc_b = t_amb if cb["coolant"] is None else min(t_amb, cb["coolant"])
            tc_m = t_amb if cs["coolant"] is None else min(t_amb, cs["coolant"])
            loop_b = uac_b * (tb - tc_b)
            loop_m = uac_m * (tm - tc_m)
            out_b = uaa_b * (tb - t_amb) + loop_b
            out_m = uaa_m * (tm - t_amb) + loop_m
            if cb["coolant"] is not None and t_amb > cb["coolant"]:
                chill += max(loop_b, 0) * dt            # chiller does the work
            if cs["coolant"] is not None and t_amb > cs["coolant"]:
                chill += np.maximum(loop_m, 0).sum() * dt
            tb += dt * (q_b - out_b) / cth_b
            if n_spr:
                tm = tm + dt * (q_m - out_m) / cth_m
            heat_b += q_b * dt
            heat_m += np.sum(q_m) * dt
            rec_tb[t] = tb
            rec_tm[t] = tm

    regen_avail = -P[P < 0].sum() * dt * runs
    out = dict(soc_b=rec_soc_b, pb=rec_pb, soc_m=rec_soc_m, pm=rec_pm,
               regen_captured=1 - lost_regen / regen_avail,
               conv_loss_kwh=conv_loss / 3.6e6)
    if not thermal:
        out["dmg_b"] = cycle_damage(rec_soc_b, rec_pb, e_bulk, LFP)
        out["life_b"] = life_years(out["dmg_b"], LFP)
        if n_spr:
            dm = np.array([cycle_damage(rec_soc_m[:, i], rec_pm[:, i], e_spr,
                                        LTO) for i in range(n_spr)])
            out["dmg_m"] = dm
            out["life_s"] = life_years(dm.max(), LTO)    # weakest link
            out["eta_s"] = dm.mean() / dm.max()
        else:
            out["life_s"] = np.inf
        return out

    # ---- thermal ageing, per day: each run rainflow-counted on its own ----
    park = thermal["park_c"]
    runs_sl = [slice(i * T1, (i + 1) * T1) for i in range(runs)]
    d_b = sum(cycle_damage(rec_soc_b[s], rec_pb[s], e_bulk, LFP, rec_tb[s])
              for s in runs_sl)
    out.update(temp_b=rec_tb, temp_m=rec_tm, heat_b_kwh=heat_b / 3.6e6,
               heat_m_kwh=heat_m / 3.6e6, heat_kwh=(heat_b + heat_m) / 3.6e6,
               chill_heat_kwh=chill / 3.6e6, dmg_b=d_b)
    out["cal_b"] = calendar_per_year(rec_tb, park, LFP)
    out["life_b"] = 1 / (d_b * DAYS_PER_YEAR + out["cal_b"])
    if n_spr:
        lives, dms = [], []
        for i in range(n_spr):
            d = sum(cycle_damage(rec_soc_m[s, i], rec_pm[s, i], e_spr, LTO,
                                 rec_tm[s, i]) for s in runs_sl)
            cal = calendar_per_year(rec_tm[:, i], park, LTO)
            dms.append(d * DAYS_PER_YEAR + cal)
        dms = np.array(dms)
        out["wear_m"] = dms                               # fraction / year
        out["life_s"] = 1 / dms.max()                     # weakest link
        out["eta_s"] = dms.mean() / dms.max()
    else:
        out["life_s"] = np.inf
    return out


def cost(e_bulk, n_spr, e_spr=2.0):
    return (e_bulk * LFP.usd_per_kwh + n_spr * e_spr * LTO.usd_per_kwh
            + (CONTROLS_USD if n_spr else 0))


# ============================================================ experiments ==

def fig_timescales(P):
    print("\n[B1] Roles are timescales")
    r = simulate(P, e_bulk=45, n_spr=5, tau_b=60)
    t0 = 3600 + 600
    w = slice(t0, t0 + 900)
    tm = (np.arange(len(P))[w] - t0) / 60
    fig, axes = plt.subplots(3, 1, figsize=(10, 7), sharex=True,
                             gridspec_kw=dict(height_ratios=[1.4, 1, 0.8]))
    ax = axes[0]
    ax.plot(tm, P[w] / 1e3, color="#b4b4b4", lw=1.2, label="load")
    ax.plot(tm, r["pb"][w] / 1e3, color=BLUE, label="bulk (LFP)")
    ax.set_ylabel("kW")
    ax.legend(loc="upper right", ncol=2)
    ax.set_title("Bulk carries the slow part of the load", loc="left")
    ax = axes[1]
    ax.plot(tm, r["pm"][w].sum(1) / 1e3, color=ORANGE, lw=1.4)
    ax.set_ylabel("kW")
    ax.set_title("Sprinters (LTO) carry the fast part", loc="left")
    ax = axes[2]
    ax.plot(tm, r["soc_m"][w].mean(1) * 100, color=AQUA)
    ax.axhline(50, color=INK2, lw=1)
    ax.set_ylabel("SoC %")
    ax.set_ylim(30, 70)
    ax.set_xlabel("minutes (urban heatwave trace)")
    ax.set_title("Alignment keeps the sprinters centred, ready for either "
                 "direction", loc="left")
    fig.tight_layout()
    save(fig, "B1_roles_are_timescales.png")

    alone = simulate(P, e_bulk=45, n_spr=0)
    c_alone = np.abs(alone["pb"]) / 45e3
    c_ens = np.abs(r["pb"]) / 45e3
    print(f"  45 kWh bulk alone : peak {c_alone.max():.2f}C  "
          f"p99 {np.percentile(c_alone, 99):.2f}C  rms {np.sqrt((c_alone**2).mean()):.2f}C")
    print(f"  45 kWh bulk + LTO : peak {c_ens.max():.2f}C  "
          f"p99 {np.percentile(c_ens, 99):.2f}C  rms {np.sqrt((c_ens**2).mean()):.2f}C")
    swing = r["soc_m"].mean(1)
    print(f"  sprinter mean SoC stays in [{swing.min():.2f}, {swing.max():.2f}]")


def fig_rotation(P):
    print("\n[B2] Rotate only what can't be shared (inside the sprinter class)")
    cases = [("all", "All on, share equally"),
             ("fixed", "Shed by fixed priority"),
             ("rotate", "Shed and rotate by SoC")]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), sharey=True)
    res = {}
    for ax, (key, title) in zip(axes, cases):
        r = simulate(P, e_bulk=45, n_spr=5, tau_b=60, dispatch=key)
        res[key] = r
        dm = r["dmg_m"] * RUNS_PER_DAY * DAYS_PER_YEAR * 100   # % life / yr
        x = np.arange(5)
        ax.bar(x, dm, width=0.6, color=[BLUE if key != "fixed" else RED][0],
               edgecolor="white", linewidth=2)
        ax.set_xticks(x, [f"LTO {i+1}" for i in x])
        ax.set_title(title, loc="left")
        ax.grid(axis="x", visible=False)
        ax.text(0.02, 0.97,
                f"converter loss {r['conv_loss_kwh'] * RUNS_PER_DAY * DAYS_PER_YEAR:,.0f} kWh/yr\n"
                f"weakest module sets class life: {r['life_s']:.1f} yr",
                transform=ax.transAxes, va="top", fontsize=9, color=INK,
                bbox=dict(fc="white", ec="none", alpha=0.85))
        print(f"  {title:26s} conv loss {r['conv_loss_kwh']*600:7.0f} kWh/yr  "
              f"class life {r['life_s']:5.1f} yr  budget used at EOL "
              f"{r['eta_s']:.0%}")
    axes[0].set_ylabel("cycle wear, % of life per year")
    top = max(res[k]["dmg_m"].max() for k in res) * 600 * 100
    for ax in axes:
        ax.set_ylim(0, top * 1.45)
    fig.suptitle("Five sprinter modules, same duty, three ways to run their "
                 "converters", x=0.07, y=1.04, ha="left", color=INK,
                 fontsize=12, fontweight="bold")
    save(fig, "B2_rotate_within_class.png")


USD_PER_KWH_ENERGY = 0.20     # value of energy lost to friction brakes / converters
TAU_B = 60.0                  # bulk time constant used for sizing
SPR_TOTALS = [0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0]   # kWh, as 5 modules
BULKS = [30, 45, 75]


def design_grid(P):
    """Every bulk size x sprinter size x climate, plus bulk-only baselines."""
    rows = []
    per_year = RUNS_PER_DAY * DAYS_PER_YEAR
    regen_avail = -P[P < 0].sum() / 3.6e6
    for cold in [False, True]:
        for eb in BULKS:
            for st in [0.0] + SPR_TOTALS:
                n = 0 if st == 0 else 5
                r = simulate(P, eb, n, e_spr=st / 5 if n else 2.0,
                             tau_b=TAU_B, cold=cold)
                life = min(r["life_b"], r["life_s"])
                lost = (1 - r["regen_captured"]) * regen_avail
                e_cost = (lost + r["conv_loss_kwh"]) * per_year * USD_PER_KWH_ENERGY
                capex = (eb * LFP.usd_per_kwh + st * LTO.usd_per_kwh
                         + (CONTROLS_USD if n else 0))
                rows.append(dict(
                    climate="cold" if cold else "warm", bulk_kwh=eb,
                    sprinter_kwh=st, life_bulk_yr=r["life_b"],
                    life_sprinter_yr=r["life_s"], life_system_yr=life,
                    sync_ratio=r["life_s"] / r["life_b"],
                    regen_captured=r["regen_captured"],
                    energy_lost_kwh_yr=(lost + r["conv_loss_kwh"]) * per_year,
                    capex_usd=capex,
                    usd_per_service_year=capex / life + e_cost))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "B5_design_grid.csv", index=False)
    return df


def crossing(x, lb, ls):
    """x where bulk life == sprinter life (log-interpolated); None if none."""
    d = np.log(lb) - np.log(ls)
    for i in range(len(d) - 1):
        if d[i] * d[i + 1] <= 0 and d[i] != d[i + 1]:
            f = d[i] / (d[i] - d[i + 1])
            lx = np.log(x[i]) + f * (np.log(x[i + 1]) - np.log(x[i]))
            ly = np.log(lb[i]) + f * (np.log(lb[i + 1]) - np.log(lb[i]))
            return float(np.exp(lx)), float(np.exp(ly))
    return None


def fig_sizing(df):
    print("\n[B3] Synchronized ageing is a sizing equation")
    cols = {30: ORANGE, 45: BLUE, 75: VIOLET}
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), sharey=True)
    for ax, climate in zip(axes, ["warm", "cold"]):
        for eb in BULKS:
            d = df[(df.climate == climate) & (df.bulk_kwh == eb)
                   & (df.sprinter_kwh > 0)].sort_values("sprinter_kwh")
            x = d.sprinter_kwh.to_numpy()
            lb, ls = d.life_bulk_yr.to_numpy(), d.life_sprinter_yr.to_numpy()
            ax.plot(x, lb, color=cols[eb], label=f"{eb} kWh LFP bulk")
            if eb == BULKS[0]:   # sprinter life does not depend on bulk size
                ax.plot(x, ls, color=INK, ls=(0, (4, 2)), lw=1.8,
                        label="LTO sprinter class (same for every bulk)")
            c = crossing(x, lb, ls)
            if c:
                ax.plot(*c, "o", ms=10, color=cols[eb], mec="white", mew=2,
                        zorder=6)
                print(f"  {climate} {eb} kWh bulk: synchronized at "
                      f"{c[0]:.2f} kWh of sprinters, {c[1]:.1f} yr")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xticks([0.5, 1, 2, 5, 10], ["0.5", "1", "2", "5", "10"])
        ax.set_yticks([1, 2, 5, 10, 20], ["1", "2", "5", "10", "20"])
        ax.set_xlabel("sprinter class size, kWh of LTO (5 modules)")
        ax.set_title("Warm" if climate == "warm" else
                     "Near 0 °C: LFP charge capped at 0.3C", loc="left")
    axes[0].set_ylabel("years to end of life")
    h, lab = axes[0].get_legend_handles_labels()
    order = sorted(range(len(lab)), key=lambda i: "LTO" in lab[i])
    axes[0].legend([h[i] for i in order], [lab[i] for i in order],
                   loc="lower right", fontsize=8.5)
    fig.suptitle("Two classes, two life curves. Synchronized sizing is where "
                 "they cross (large dots)", x=0.07, y=1.03, ha="left",
                 color=INK, fontsize=12, fontweight="bold")
    save(fig, "B3_sync_is_sizing.png")


def lowpass(P, tau):
    y, s = np.empty_like(P), P[0]
    for i, p in enumerate(P):
        s += (p - s) / tau
        y[i] = s
    return y


def wear_bands(P, e_bulk, chem):
    """Split a bulk-only pack's yearly wear by who could carry it instead."""
    from dataclasses import replace  # noqa: F401
    per_year = RUNS_PER_DAY * DAYS_PER_YEAR

    def dmg(pb):
        soc = SOC_TOP - np.cumsum(pb) / (e_bulk * 3.6e6)
        return cycle_damage(soc, pb, e_bulk, chem) * per_year

    d_all = dmg(P)
    d_60 = dmg(lowpass(P, 60.0))
    d_flat = dmg(np.full_like(P, P.mean()))
    return dict(calendar=1 / chem.cal_years, slow=d_flat,
                mid=max(d_60 - d_flat, 0), fast=d_all - d_60)


def fig_wear_spectrum(P):
    print("\n[B4] Where the bulk's wear lives")
    from dataclasses import replace
    segs = [("calendar", "calendar: nobody can carry it", "#b4b4b4"),
            ("slow", "the shift-long discharge: only the bulk", BLUE),
            ("mid", "minutes-scale swings: a large sprinter class", AQUA),
            ("fast", "seconds-scale bursts: sprinters (τ_b = 60 s)", ORANGE)]
    fig, axes = plt.subplots(1, 2, figsize=(14, 3.6), sharex=True,
                             gridspec_kw=dict(wspace=0.42))
    for ax, k in zip(axes, [1.3, 1.0]):
        chem = replace(LFP, k=k)
        ys = np.arange(len(BULKS))
        for yi, eb in zip(ys, BULKS):
            b = wear_bands(P, eb, chem)
            tot = sum(b.values())
            left = 0
            for key, label, col in segs:
                w = b[key] / tot * 100
                ax.barh(yi, w, left=left, height=0.55, color=col,
                        edgecolor="white", linewidth=2,
                        label=label if yi == 0 else None)
                left += w
            reach = (b["fast"] + b["mid"]) / tot
            ceiling = 1 / (b["calendar"] + b["slow"])
            print(f"  k={k} bulk {eb:3d} kWh: life {1/tot:4.1f} yr; sprinter-"
                  f"reachable wear {reach:.0%}; life ceiling with perfect "
                  f"sprinters {ceiling:4.1f} yr")
            ax.text(101, yi, f"{1/tot:.1f} → {ceiling:.1f} yr", va="center",
                    fontsize=9, color=INK)
        ax.set_yticks(ys, [f"{eb} kWh bulk" for eb in BULKS])
        ax.set_xlim(0, 100)
        ax.grid(axis="y", visible=False)
        ax.set_xlabel("share of yearly wear, %")
        ax.set_title(f"Wear grows as DoD^{k:g}" +
                     (" (shallow cycles cheap)" if k > 1 else
                      " (every kWh counts the same)"), loc="left")
    axes[0].legend(loc="upper left", bbox_to_anchor=(0.0, -0.26), ncol=2,
                   fontsize=9)
    fig.text(0.125, -0.32, "Right of each bar: life with the bulk alone → "
             "ceiling if perfect sprinters took every seconds- and "
             "minutes-scale swing", color=INK2, fontsize=9)
    fig.suptitle("A sprinter can only take the wear that lives at its "
                 "timescale", x=0.07, y=1.04, ha="left", color=INK,
                 fontsize=12, fontweight="bold")
    save(fig, "B4_wear_spectrum.png")


def fig_cost(df):
    print("\n[B5] Cost per year of service")
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.2), sharey=True)
    cols = {30: ORANGE, 45: BLUE, 75: VIOLET}
    for ax, climate in zip(axes, ["warm", "cold"]):
        for eb in BULKS:
            d = df[(df.climate == climate) & (df.bulk_kwh == eb)].sort_values(
                "sprinter_kwh")
            base = d[d.sprinter_kwh == 0].usd_per_service_year.iloc[0]
            e = d[d.sprinter_kwh > 0]
            ax.plot(e.sprinter_kwh, e.usd_per_service_year, color=cols[eb],
                    marker="o", ms=4, label=f"{eb} kWh bulk + sprinters")
            ax.axhline(base, color=cols[eb], lw=1, ls=(0, (1, 2)))
            best = e.loc[e.usd_per_service_year.idxmin()]
            print(f"  {climate} {eb:3d} kWh: bulk only ${base:,.0f}/yr "
                  f"(life {d.iloc[0].life_system_yr:.1f} yr, regen "
                  f"{d.iloc[0].regen_captured:.0%}) | best ensemble "
                  f"${best.usd_per_service_year:,.0f}/yr at "
                  f"{best.sprinter_kwh:g} kWh (life {best.life_system_yr:.1f}"
                  f" yr, sync ratio {best.sync_ratio:.2f})")
        ax.set_xscale("log")
        ax.set_xticks([0.5, 1, 2, 5, 10], ["0.5", "1", "2", "5", "10"])
        ax.set_xlabel("sprinter class size, kWh of LTO")
        ax.set_title("Warm" if climate == "warm" else
                     "Near 0 °C: LFP charge capped at 0.3C", loc="left")
    axes[0].set_ylabel("USD per year of service\n(hardware + lost energy)")
    from matplotlib.lines import Line2D
    h, lab = axes[0].get_legend_handles_labels()
    h.append(Line2D([], [], color=INK2, lw=1, ls=(0, (1, 2))))
    lab.append("dotted: the same bulk with no sprinters")
    axes[0].legend(h, lab, loc="upper left", bbox_to_anchor=(0, -0.2),
                   ncol=4, fontsize=8.5)
    fig.suptitle("What a year of service costs, by sprinter size",
                 x=0.07, y=1.03, ha="left", color=INK, fontsize=12,
                 fontweight="bold")
    save(fig, "B5_cost_per_service_year.png")


if __name__ == "__main__":
    P = load_trace()
    print(f"duty: {len(P)/3600:.2f} h per run, mean {P.mean()/1e3:.1f} kW, "
          f"peak {P.max()/1e3:.1f} kW, deepest regen {P.min()/1e3:.1f} kW")
    fig_timescales(P)
    fig_rotation(P)
    grid = design_grid(P)
    fig_sizing(grid)
    fig_wear_spectrum(P)
    fig_cost(grid)
