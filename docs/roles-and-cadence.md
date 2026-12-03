# Roles and cadence — first simulation results

**Status:** first per-unit simulations. The demand signal is synthetic and the wear model uses
assumed, LFP-like parameters, so treat every number as directional. To reproduce:

```
python3 experiments/freq_reg.py --days 5         # identical units
python3 experiments/freq_reg_hetero.py --days 5  # LFP + LTO vs LFP-only, equal cost
python3 experiments/sweep_hetero.py              # sensitivity sweep
python3 experiments/hess_check.py                # textbook hybrid control
```

Raw outputs are in [`experiments/results/`](../experiments/results/).

---

## 1. The concept as stated

There are three roles: **anchor**, **mediators** and **sprinters**. The cadence rotates these
roles through the units. Sprinters take a turn as the anchor, and anchors have to sprint.

## 2. How the simulator implements it

| Piece | Implementation |
|---|---|
| Anchor | carries the slow band of the demand (time scales > 300 s) |
| Mediators | carry the middle band (10–300 s) **and** do the alignment work: they absorb the energy that brings sprinters back to 50% charge, and anchors absorb the same for mediators |
| Sprinters | carry the fast band (< 10 s) |
| Cadence | `ring`: roles shift one place around the pool every 2 h<br>`steer`: every 2 h the hardest role goes to the unit with the most life left<br>`soft`: a dial from pure sharing (0) to hard roles (1) |
| Units | per-unit charge, losses and temperature; wear = cycle depth^k (rainflow) + C-rate stress + calendar, scaled for temperature |
| Service | 1 MW frequency response, 15 × 70 kWh units, ±5–15% unit-to-unit spread |
| Baseline | **share**: every unit carries its capacity-weighted slice of everything (a normal parallel pack) |

## 3. Identical units: sharing wins

5-day run, wear exponent k = 1.3:

| policy | mean life (yr) | first unit EOL (yr) | life spread | losses | energy circulating inside the pool |
|---|---|---|---|---|---|
| share | 7.7 | 6.9 | 19% | 2.6% | 0% |
| **share, steered** | **7.7** | **7.2** | **9%** | 2.6% | 0% |
| fixed roles 8-3-4 | 6.1 | 2.6 | 164% | 4.1% | 38% |
| ring rotation 8-3-4 | 4.8 | 4.3 | 25% | 4.1% | 37% |
| steered rotation 8-3-4 | 4.7 | 4.7 | 1% | 4.1% | 38% |
| ring 4-4-7 (≈ 2:2:3) | 4.9 | 4.5 | 22% | 3.9% | 31% |

The `soft` dial moves smoothly from the sharing result to the hard-roles result. No setting in
between beats sharing, at any k from 1.0 to 2.0.

**Why roles lose when all units are the same**

1. **The pool gets fragmented.** Each role uses only one strength of its units. Anchors need
   energy, sprinters and mediators need power. Sized from the demand, the roles need about
   17 + 6 + 7 ≈ **31 units' worth** of capacity. Sharing needs about 15, because every unit
   contributes energy *and* power at once.
2. **Energy circulates inside the pool.** When the bands have opposite signs, for example slow
   demand positive while the fast band is negative, one role charges while another discharges.
   31–38% of the demand is moved twice. That costs losses (2.6% → 4.1%) and extra cycling.
3. **Rotation fixes a problem the roles created.** It brings the life spread from 164% back to
   about 25%, but it cannot recover the mean life. Every unit now takes its turn in the worst
   role, and every role change triggers more alignment flows.

**What survives: steering.** Steering on measured health works under every dispatch. On roles it
cut the spread to 1%. On plain sharing ("share, steered": units that wear faster carry slightly
less) it halved the spread from 19% to 9% at zero cost. This is the strongest result so far.

## 4. LFP + LTO at equal cost: plain LFP still wins here

| policy (1 MW service, about $120k of cells) | replacement cost / year |
|---|---|
| **LFP-only, share** | **$14.1k** |
| mixed, share | $14.9k |
| mixed, fixed roles (LTO sprint) | $23.0k |
| mixed, ring within class | $23.0k |
| mixed, ring across classes (LTO anchors, LFP sprints) | $24.2k |
| mixed, steer within class | $23.2k |

- **Rotating across classes was the worst option**, as predicted. It hands each chemistry the job
  it is worst at for part of the time.
- **The sweeps flip nothing.** That holds even with LFP three times as sensitive to high rates, at
  2 MW of service, and with the textbook hybrid split (LTO takes the fast band, all LFP share the
  rest, band edge 10–300 s). LFP-only sharing is cheapest in every cell. At $500/kWh, the LTO
  premium buys less relief than simply buying 50% more LFP, which lowers every unit's C-rate and
  cycle depth.

This matches what the industry does: frequency-response plants are almost all single-chemistry.
I picked frequency regulation because the napkin math said zero-net demand gives the sprinter the
most room to relieve the bulk. But relief only matters if the fast content actually hurts the
bulk, and here it barely does.

## 5. Why the paceline intuition doesn't transfer, and where it does

A rotating paceline in cycling works for two reasons:

- **The front position is indivisible.** Only one rider can be at the front, so the cost of the
  front can't be shared at the same moment. It can only be taken in turns.
- **Following is cheap** (drafting).

In a battery pool, power is *divisible*. Every unit can take its slice of the peak at the same
moment, so there is no front to rotate. Sharing does what rotation is trying to do, instantly and
without the circulation penalty.

That refines Lever 1 in [napkin.md](napkin.md). **Rotation beats sharing only when one of these is
true:**

1. **The role is indivisible.** Only a few units can hold it at a time.
2. **Engagement has a fixed cost**, such as running hours, start events, or idle losses.
3. **Rest brings recovery** that sharing would not give.

Plenty of real systems have indivisible roles:

| System | Indivisible role |
|---|---|
| **Switched-bus battery packs** | modules are switched onto one of three buses, each with *one* converter, instead of every module having its own converter. Roles become physical, and the cadence is what lets cheap hardware wear like expensive hardware. |
| Microgrids | the one grid-forming unit that holds voltage and frequency |
| Pump stations | the one pump on the variable-speed drive |
| CPUs | the core allowed to boost |
| SSDs | the blocks currently acting as SLC cache |
| Teams | on-call |

## 6. Next

1. **Switched-bus architecture experiment.** This is the most promising home for anchor /
   mediator / sprinter rotation. Compare N per-module converters against 3 role buses plus a
   contactor matrix with cadence and steering, on converter cost plus wear. The hypothesis to
   test is that cadence plus steering recovers most of sharing's life at a fraction of the
   power-electronics cost.
2. **Make steered sharing the default** in the core. It is free and it works.
3. **Real frequency data.** The UK and Nordic grid operators publish it, but this environment's
   network policy blocks those hosts. It needs `api.neso.energy` (or similar) allowed.
4. **Where hybrids do pay:** cold-climate regen (lithium plating), heavy-regen machines (cranes,
   haul trucks) and small high-power packs. Also find the LTO price at which the hybrid breaks
   even.
