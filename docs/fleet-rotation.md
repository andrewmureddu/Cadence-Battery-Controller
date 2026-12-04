# Fleet-level rotation: vehicles take turns on the hard routes

**Status:** napkin-level, two-scale simulation. It covers 20 years and 10 seeds per scenario. The
synthetic v0 drive traces, prices and the aging knee are assumed values. To reproduce:

```
python3 experiments/fleet_rotation.py --rebuild            # measure the route table (~2 min)
python3 experiments/fleet_rotation.py --knee 4 --mixed-age  # one scenario (seconds)
```

Results are in [`experiments/results/`](../experiments/results/) (`fleet_rotation_*.md`).

---

## 1. Why this experiment

Every earlier test found that rotation loses to sharing whenever the load can be shared. A vehicle
can't be shared: it drives the hard route today or it doesn't. So if rotation wins anywhere, it
should win here.

## 2. Setup

**Fleet.** 13 vehicles, each with a 75 kWh LFP pack, serve 12 routes every day: 4 hard, 4 medium
and 4 easy. One vehicle rests as the spare.

| Route | Duty | Energy |
|---|---|---|
| hard | 6 h urban | about 51 kWh; a pack below 79% health can't finish it |
| medium | 6 h mountain | heavy braking |
| easy | 3 h urban | about 26 kWh |
| rest | parked | calendar aging only |

**Two scales.**

1. **Route table.** The per-second simulator measures each route's daily pack wear at 100%, 95%,
   90%, 85% and 80% health, with the pack held at 25 °C. An aged pack has less capacity, so it runs
   deeper cycles on the same route.
2. **Fleet model.** A day-by-day model over 20 years, built on that table.

**Fleet rules.**

- Each pack's wear rate varies by ±15% (manufacturing spread).
- A pack is retired at 80% health.
- The shop replaces **one pack a day**.
- When the planned vehicle can't do a route, a dispatcher swaps in a capable one. A route nobody
  can drive fails.

**Costs.**

- A replacement costs $8,000 (pack plus labour).
- A failed route costs $800.
- Packs still in service at the end are credited for the life they have left.

**Policies.**

| policy | rule |
|---|---|
| fixed | every vehicle keeps its own route forever |
| ring | route assignments rotate one place around the fleet every day |
| steer, synchronize | hardest routes go to the healthiest packs, so the whole fleet ages together |
| steer, stagger | hardest routes go to the packs furthest behind their own target retirement date; targets are spread out (the cadence's health-trajectory steering, aiming for staggered retirements) |

**Scenarios.**

- **Fleet start:** all new on day 0, or already in service at mixed ages.
- **Aging knee:** none, or late-life acceleration. With the knee, cycling wear grows 5× by 80%
  health, as seen in some real cells.

## 3. Route table

| route | life used per year if driven daily (at 100% / 90% / 80% health) |
|---|---|
| hard | 0.147 / 0.155 / 0.166 |
| medium | 0.147 / 0.156 / 0.167 |
| easy | 0.121 / 0.124 / 0.129 |
| rest | 0.099 / 0.099 / 0.099 |

**Calendar aging dominates.** A parked pack still uses 0.099 of a life per year. Even the hardest
route adds only 50% on top of that.

## 4. Results: cost per year (mean of 10 seeds)

| scenario | fixed | ring | steer, sync | steer, stagger |
|---|---|---|---|---|
| no knee, fleet starts new | $9,615 | **$9,528** | $13,894 | $9,553 |
| no knee, mixed-age fleet | $12,113 | $12,127 | $12,255 | **$12,108** |
| knee, fleet starts new | **$11,443** | $11,819 | $18,514 | $12,477 |
| knee, mixed-age fleet | $14,419 | $14,507 | $14,471 | **$14,100** |

New and mixed-age fleets aren't comparable to each other: the mixed-age fleet starts with life
already used.

**Supporting numbers**

| | fixed | ring | steer, sync | steer, stagger |
|---|---|---|---|---|
| pack life used per year (knee, mixed-age) | 2.43 | 2.44 | **2.33** | 2.37 |
| biggest replacement wave, packs in 30 days (no knee, new) | 2.3 | 2.9 | **12.1** | 4.1 |
| failed routes over 20 years (no knee, new) | 0 | 0.2 | **111** | 2.6 |
| failed routes with a 3-packs-a-day shop (no knee, new) | 0 | 0.2 | 40 | 2.1 |

## 5. What it means

**1. Synchronizing retirements is the expensive mistake.**

- When the fleet ages together, packs retire in a wave: 12 or more in a month.
- The shop and the single spare can't absorb that, routes fail, and cost rises 45–60%.
- A faster shop helps but doesn't fix it: one spare still can't cover several vehicles out at once.
- This settles the synchronize-vs-stagger question from [napkin.md](napkin.md) (Lever 3).
  **Synchronizing pays only if replacements are cheap to batch *and* the fleet has spare capacity
  for the outage.** Here neither holds.

**2. Total wear barely moves, because the work is fixed.**

- Every day the same 12 routes must be driven, so whatever the policy, the fleet does the same
  work.
- Without a knee, wear is nearly linear, and all policies use the same pack life per year
  (1.82–1.83). Rotation just moves *when* packs retire.
- **With an aging knee, steering matters.** Keeping worn packs off the hard routes cuts pack life
  used by 3–4% (2.43 → 2.33–2.37 per year).
- **Staggered steering** turns that into the lowest cost in the mixed-age fleet (−2.2% against
  fixed) without causing waves.

**3. Plain ring rotation is safe but buys nothing here.** It evens out hard-route days almost
perfectly (2,244–2,249 days per vehicle). Manufacturing spread then stops retirements from bunching
too much. But with no convexity to exploit, equal wear isn't worth anything by itself.

**4. Fixed assignment is a surprisingly good crude staggerer.** Hard-route packs die first and
easy-route packs last, so retirements spread out on their own. In the "knee, fleet starts new"
scenario it beat every steering policy.

**5. Staggered steering is only as good as its life forecast.**

- It steers each pack toward a target retirement date.
- When the knee shortened lives faster than the controller's estimate could adapt (a new fleet with
  no retirement history), every pack looked behind schedule and the rule collapsed into
  synchronizing: 7 replacements in a month and 23 failed routes.
- With a mixed-age fleet, the forecast had real retirements to learn from, and the rule worked.
- **A fleet controller needs a decent state-of-health and life forecast, and a fallback that keeps
  retirements apart when the forecast is wrong.**

**Predictions vs results**

| | Prediction | Result |
|---|---|---|
| F1 | fixed: hard-route packs die sooner, and aged packs can't do the hard route | first part confirmed (first replacement at 5.8 yr vs 6.3–7.1); the feasibility limit rarely bit |
| F2 | ring uses less pack life and causes waves | rejected on both counts: same pack life, and only mild bunching |
| F3 | steer-sync gives tighter waves | strongly confirmed: +45–60% cost when the fleet starts new |
| F4 | steer-stagger has the lowest cost | in 2 of 4 scenarios (both mixed-age); a near-tie in one; it lost when its life forecast was wrong |
| F5 | the gain comes from keeping aged packs off the hard route, not convexity | rejected: with no knee there is no gain; with a knee the gain *is* the convexity |

## 6. Caveats

- The route table uses one climate (pack at 25 °C) and the synthetic v0 traces. Seasons and cold
  routes are not modelled.
- The knee shape and strength are assumptions.
- Costs are napkin values. Downtime other than failed routes, and bulk pricing for batched
  replacements, are not modelled; bulk pricing would help synchronizing.
- A pack's wear depends only on its route and health. Rest periods don't help recovery.

## 7. Across all five experiments

| Lever | What the simulations say |
|---|---|
| **Sharing** | When the load or resource can be split (power across modules, heat across a pack), sharing beats roles and rotation every time. |
| **Steering on measured health** | Always helps somewhat. It pays most when late-life wear speeds up (the knee) and when it aims at a **staggered** schedule. |
| **Rotation** | Pays only to reset a role whose state saturates (the heated group on long descents) or to even out roles that can't be shared. Even then, its value is in *timing* retirements, not in reducing total wear. |
| **Synchronizing aging** | The v0 goal of synchronized aging turns out to be the costly option whenever replacement capacity is limited. Staggering is the better default. |
