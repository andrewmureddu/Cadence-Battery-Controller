"""
Heat: the thermal follow-up to embodiment.py.

    python3 thermal.py      # writes figures/T*.png and prints the tables

Same controller, same traces, now with temperature:
  * each class is a lumped thermal mass heated by its own I²R loss
    (loss fraction at 1C: LFP 2 %, LTO 0.8 %),
  * every module leaks heat to ambient; a liquid loop adds a path to a
    coolant that a chiller holds at 30 °C (COP 3) when ambient is hotter,
  * cycle and calendar ageing speed up with temperature (Arrhenius,
    referenced to 25 °C),
  * the day's two runs are simulated back to back, so heat carries over.

Climates. "Heatwave": every duty day is like the repository's stress traces
(35 °C for the mountain run, 42 °C for the urban runs), parked at 32 °C the
rest of the time; a stress test, not an average year. "Temperate": 20 °C on
duty, parked at 15 °C.

Two ways to split the load between bulk and sprinters:
  low-pass  bulk takes the slow part (tau_b = 60 s), sprinters the fast part
  peak cap  bulk takes everything up to a C-rate cap, sprinters only the peaks
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import embodiment as E  # noqa: E402
from embodiment import (INK, INK2, BLUE, ORANGE, AQUA, VIOLET, save,  # noqa: E402
                        LFP, LTO, CONTROLS_USD, DAYS_PER_YEAR,
                        USD_PER_KWH_ENERGY)

PASSIVE = dict(ua_amb=1.0, ua_cool=0.0, coolant=None)       # still air
CHILLED_BULK = dict(ua_amb=0.5, ua_cool=10.0, coolant=30.0)  # cold plates
CHILLED_SPR = dict(ua_amb=0.5, ua_cool=30.0, coolant=30.0)   # power modules
COP = 3.0
LIQUID_USD_PER_KWH = 20.0     # cold plates, pump, plumbing per kWh cooled
CHILLER_USD = 1000.0          # once, if any liquid loop exists

SPLITS = {"low-pass": None, "cap 1.0C": 1.0, "cap 0.7C": 0.7,
          "cap 0.5C": 0.5}
SPR_SIZES = [2.0, 3.5, 5.0, 7.5]
BULKS = [30, 45, 75]


def climate(P, name):
    if name == "heatwave":
        return np.r_[np.full(3600, 35.0), np.full(len(P) - 3600, 42.0)], 32.0
    return np.full(len(P), 20.0), 15.0


def run(P, clim, e_bulk, e_spr, split, bulk_cool, spr_cool):
    amb, park = climate(P, clim)
    n = 5 if e_spr else 0
    r = E.simulate(P, e_bulk, n, e_spr=(e_spr / 5 if n else 1.0), tau_b=60.0,
                   cap_c=SPLITS[split] if n else None,
                   thermal=dict(amb=amb, park_c=park, bulk=bulk_cool,
                                spr=spr_cool))
    life = min(r["life_b"], r["life_s"])
    regen_day = -P[P < 0].sum() / 3.6e6 * E.RUNS_PER_DAY
    lost_regen = (1 - r["regen_captured"]) * regen_day
    loss_day = (lost_regen + r["conv_loss_kwh"] + r["heat_kwh"]
                + r["chill_heat_kwh"] / COP)
    liquid = (bulk_cool["ua_cool"] > 0, n > 0 and spr_cool["ua_cool"] > 0)
    cool_usd = (LIQUID_USD_PER_KWH * (e_bulk * liquid[0] + e_spr * liquid[1])
                + (CHILLER_USD if any(liquid) else 0))
    bulk_usd = e_bulk * LFP.usd_per_kwh + LIQUID_USD_PER_KWH * e_bulk * liquid[0]
    capex = (e_bulk * LFP.usd_per_kwh + e_spr * LTO.usd_per_kwh
             + (CONTROLS_USD if n else 0) + cool_usd)
    energy_yr = loss_day * DAYS_PER_YEAR
    return dict(r=r, life=life, life_b=r["life_b"], life_s=r["life_s"],
                tb_max=r["temp_b"].max(),
                tm_max=r["temp_m"].max() if n else np.nan,
                heat_b=r["heat_b_kwh"], heat_m=r["heat_m_kwh"],
                conv=r["conv_loss_kwh"], loss_day=loss_day,
                capex=capex, bulk_side_usd=bulk_usd + (CHILLER_USD if liquid[0] else 0),
                energy_yr=energy_yr,
                usd_yr=capex / life + energy_yr * USD_PER_KWH_ENERGY)


def hours(n):
    return np.arange(n) / 3600


# ------------------------------------------------------------------------
def fig_heat_day(P):
    print("\n[T1] A heatwave day, 30 kWh bulk with no active cooling")
    alone = run(P, "heatwave", 30, 0, "low-pass", PASSIVE, PASSIVE)
    lp_hot = run(P, "heatwave", 30, 5, "low-pass", PASSIVE, PASSIVE)
    lp = run(P, "heatwave", 30, 5, "low-pass", PASSIVE, CHILLED_SPR)
    pk = run(P, "heatwave", 30, 5, "cap 0.5C", PASSIVE, CHILLED_SPR)
    amb, _ = climate(P, "heatwave")
    amb2 = np.r_[amb, amb]
    h = hours(len(amb2))
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.6), sharex=True)
    a1.plot(h, amb2, color="#b4b4b4", lw=1.4, label="ambient")
    a1.plot(h, alone["r"]["temp_b"], color=BLUE, label="bulk alone")
    a1.plot(h, lp["r"]["temp_b"], color=ORANGE,
            label="bulk, sprinters take the fast part (low-pass)")
    a1.plot(h, pk["r"]["temp_b"], color=AQUA,
            label="bulk, sprinters take only peaks above 0.5C")
    a1.set_ylabel("°C")
    a1.set_ylim(30, 52)
    a1.legend(loc="lower right", fontsize=8.5)
    a1.set_title("The bulk runs a few degrees above the weather, and "
                 "sprinters can only remove those few degrees", loc="left")
    a2.plot(h, lp_hot["r"]["temp_m"].max(1), color=ORANGE, lw=1.6,
            ls=(0, (4, 2)), label="hottest sprinter, no dedicated cooling")
    a2.plot(h, lp["r"]["temp_m"].max(1), color=ORANGE,
            label="hottest sprinter, liquid-cooled")
    a2.plot(h, pk["r"]["temp_m"].max(1), color=AQUA,
            label="hottest sprinter, liquid-cooled, peaks only")
    a2.axhline(55, color=INK2, lw=1)
    a2.text(0.05, 56.5, "≈ 55 °C, a typical cell limit", color=INK2,
            fontsize=8.5)
    a2.set_ylabel("°C")
    a2.set_xlabel("hours into the duty day (two runs back to back)")
    a2.legend(loc="upper left", fontsize=8.5)
    a2.set_title("The heat moves into the sprinters", loc="left")
    fig.tight_layout()
    save(fig, "T1_heatwave_day.png")
    for name, x in [("bulk alone", alone), ("low-pass, sprinters uncooled",
                                            lp_hot),
                    ("low-pass, sprinters liquid", lp),
                    ("peaks above 0.5C, sprinters liquid", pk)]:
        print(f"  {name:36s} bulk max {x['tb_max']:5.1f} °C  sprinter max "
              f"{x['tm_max']:6.1f} °C  bulk life {x['life_b']:.2f} yr  "
              f"sprinter life {x['life_s']:.2f} yr")


def fig_heat_budget(P):
    print("\n[T2] Where the heat goes (30 kWh bulk + 5 kWh sprinters, "
          "heatwave, sprinters liquid-cooled)")
    rows = [("bulk alone", run(P, "heatwave", 30, 0, "low-pass", PASSIVE,
                               PASSIVE))]
    for split in SPLITS:
        rows.append((split if split != "low-pass" else "low-pass (60 s)",
                     run(P, "heatwave", 30, 5, split, PASSIVE, CHILLED_SPR)))
    fig, ax = plt.subplots(figsize=(10, 3.6))
    segs = [("heat_b", "bulk I²R", BLUE), ("heat_m", "sprinter I²R", ORANGE),
            ("conv", "converters", VIOLET)]
    y = np.arange(len(rows))[::-1]
    for yi, (name, x) in zip(y, rows):
        left = 0
        for key, lab, col in segs:
            ax.barh(yi, x[key], left=left, height=0.55, color=col,
                    edgecolor="white", linewidth=2,
                    label=lab if yi == y[0] else None)
            left += x[key]
        ax.text(left + 0.08, yi, f"bulk life {x['life_b']:.2f} yr",
                va="center", fontsize=9, color=INK)
        print(f"  {name:18s} bulk I²R {x['heat_b']:.2f}  sprinter I²R "
              f"{x['heat_m']:.2f}  converters {x['conv']:.2f}  kWh/day | "
              f"bulk life {x['life_b']:.2f} yr")
    ax.set_yticks(y, [n for n, _ in rows])
    ax.set_xlabel("kWh lost per duty day")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(sum(x[k] for k, _, _ in segs) for _, x in rows) * 1.35)
    ax.legend(loc="lower right", fontsize=8.5)
    ax.set_title("Sprinters move heat; they don't remove it. Taking only the "
                 "peaks loses far less", loc="left")
    save(fig, "T2_heat_budget.png")


def design_grid(P):
    rows = []
    for clim in ["heatwave", "temperate"]:
        for eb in BULKS:
            for arch, bc in [("bulk alone, air", PASSIVE),
                             ("bulk alone, chilled", CHILLED_BULK)]:
                x = run(P, clim, eb, 0, "low-pass", bc, PASSIVE)
                rows.append(dict(climate=clim, bulk_kwh=eb, arch=arch,
                                 sprinter_kwh=0, split="", **_flat(x)))
            for arch, bc in [("ensemble, bulk air", PASSIVE),
                             ("ensemble, bulk chilled", CHILLED_BULK)]:
                for es in SPR_SIZES:
                    for split in SPLITS:
                        x = run(P, clim, eb, es, split, bc, CHILLED_SPR)
                        rows.append(dict(climate=clim, bulk_kwh=eb, arch=arch,
                                         sprinter_kwh=es, split=split,
                                         **_flat(x)))
    df = pd.DataFrame(rows)
    df.to_csv(E.OUT / "T_design_grid.csv", index=False)
    return df


def _flat(x):
    return {k: v for k, v in x.items() if k != "r"}


def fig_two_ways(df):
    print("\n[T3] Two ways to fight heat")
    best = df.loc[df.groupby(["climate", "bulk_kwh", "arch"]).usd_yr.idxmin()]
    archs = [("bulk alone, air", "#b4b4b4"), ("bulk alone, chilled", BLUE),
             ("ensemble, bulk air", ORANGE), ("ensemble, bulk chilled", AQUA)]
    fig, axes = plt.subplots(2, 2, figsize=(13, 7.2))
    for row, clim in enumerate(["heatwave", "temperate"]):
        for col, (metric, label) in enumerate(
                [("life", "years to end of life (system)"),
                 ("usd_yr", "USD per year of service")]):
            ax = axes[row, col]
            x = np.arange(len(BULKS))
            w = 0.19
            for i, (arch, colr) in enumerate(archs):
                vals = [best[(best.climate == clim) & (best.bulk_kwh == eb)
                             & (best.arch == arch)][metric].iloc[0]
                        for eb in BULKS]
                ax.bar(x + (i - 1.5) * w, vals, width=w * 0.92, color=colr,
                       edgecolor="white", linewidth=1.5,
                       label=arch if (row, col) == (0, 0) else None)
            ax.set_xticks(x, [f"{eb} kWh bulk" for eb in BULKS])
            ax.grid(axis="x", visible=False)
            ax.set_ylabel(label)
            ax.set_title(("Heatwave" if clim == "heatwave" else "Temperate")
                         + (": life" if metric == "life" else ": cost"),
                         loc="left")
    fig.legend(loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.03),
               fontsize=9)
    fig.suptitle("Cool the bulk, or add sprinters? Each bar is the cheapest "
                 "design of its kind", x=0.07, y=1.0, ha="left", color=INK,
                 fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    save(fig, "T3_two_ways.png")

    print("  climate    bulk  design                    sprinters      "
          "split      life   USD/yr")
    for _, b in best.sort_values(["climate", "bulk_kwh", "arch"]).iterrows():
        spr = f"{b.sprinter_kwh:g} kWh" if b.sprinter_kwh else "-"
        print(f"  {b.climate:9s} {b.bulk_kwh:4d}  {b.arch:24s} {spr:>9s}   "
              f"{b.split or '-':9s} {b.life:5.2f}  {b.usd_yr:7,.0f}")
    return best


def break_even(df, best):
    """Highest price the sprinter side (LTO + controls + its liquid loop)
    could have and still match the cheapest bulk-only design, taking the
    most favourable ensemble configuration for each case."""
    print("\n[T4] What the sprinter side would have to cost to break even")
    print("  (LTO + controls + their liquid loop; today's price in brackets)")
    out = []
    for clim in ["heatwave", "temperate"]:
        for eb in BULKS:
            sel = (df.climate == clim) & (df.bulk_kwh == eb)
            alone = df[sel & df.arch.str.startswith("bulk alone")].usd_yr.min()
            ens = df[sel & df.arch.str.startswith("ensemble")].copy()
            ens["x"] = ((alone - ens.energy_yr * USD_PER_KWH_ENERGY) * ens.life
                        - ens.bulk_side_usd)
            e = ens.loc[ens.x.idxmax()]
            today = e.capex - e.bulk_side_usd
            out.append(dict(climate=clim, bulk_kwh=eb, breakeven_usd=e.x,
                            today_usd=today, design=e.arch,
                            sprinter_kwh=e.sprinter_kwh, split=e.split))
            verdict = (f"${e.x:,.0f}" if e.x > 0
                       else "none: loses even if free")
            print(f"  {clim:9s} {eb:3d} kWh: {verdict:>26s}   [today "
                  f"${today:,.0f}]  via {e.arch}, {e.sprinter_kwh:g} kWh, "
                  f"{e.split}")
    return pd.DataFrame(out)


if __name__ == "__main__":
    P = E.load_trace()
    fig_heat_day(P)
    fig_heat_budget(P)
    grid = design_grid(P)
    best = fig_two_ways(grid)
    break_even(grid, best)
