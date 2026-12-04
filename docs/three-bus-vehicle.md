# Three-bus architecture on vehicle duty

**Status:** napkin-level simulation. It uses one seed, a 1-day duty cycle extrapolated to years,
the synthetic v0 drive traces, and assumed prices and cold limits. Treat the results as
directional. To reproduce:

```
python3 experiments/vehicle_three_bus.py
```

The full tables are in
[`experiments/results/vehicle_three_bus.md`](../experiments/results/vehicle_three_bus.md).

---

## 1. What was tested

**The LTO does the job it is meant for:** delivering power for spikes and absorbing braking energy.
Sprinters take every kW of braking they can, plus the part of any demand above 20 kW.

**LFP's weak spot is modelled explicitly:**

- **Cold charge acceptance.** Max charge rate falls from 2C at 25 °C to 0.5C at 0 °C and 0.2C at
  −10 °C.
- **Cold charging wears it.** Charging near that limit at −10 °C costs about 3× the normal wear
  (lithium plating risk).
- **Lost braking.** Any braking power no unit can absorb goes to the friction brakes and is lost.

**Architectures** (equal cell cost: $7.5k):

| | Pool | Power hardware |
|---|---|---|
| LFP-only, single bus | 15 × 5 kWh LFP on one passive bus | none |
| LFP-only, per-module | same, each module behind its own converter, health-steered | 225 kW of converters |
| LFP-only, three-bus ring | LFP modules rotate through anchor / mediator / sprinter buses | 70 kW of converters + 15 bus selectors |
| mixed, 2-bus hybrid | 10 × 6.5 kWh LFP on the direct bus, 5 × 0.4 kWh LTO behind one converter | 40 kW |
| mixed, three-bus fixed | 7 LFP anchors (direct), 3 LFP mediators (converter), 5 LTO sprinters (converter) | 70 kW |
| mixed, three-bus ring | as above, LFP rotate between anchor and mediator buses every hour | 70 kW + 10 selectors |
| mixed, three-bus steer | as above, healthiest LFP gets the hardest role; mediators carry 0.7× load share | 70 kW + 10 selectors |
| mixed, per-module | every module behind its own converter, health-steered | 235 kW |

**Duty and costs**

- **Duty:** 6 h/day of driving (v0 urban or mountain trace, drive + HVAC), then a depot charge at
  11 kW, then rest.
- **Pack temperature:** held at 25 °C, 0 °C or −10 °C.
- **Yearly cost** = cell wear + power hardware (spread over 12 years) + lost energy at $0.20/kWh.

## 2. Results: total cost per year

| scenario | LFP-only, single bus | mixed, 2-bus hybrid | mixed, three-bus fixed | mixed, three-bus ring | mixed, three-bus steer | per-module (best of LFP / mixed) |
|---|---|---|---|---|---|---|
| urban, 25 °C | **$1,111** | $1,544 | $1,734 | $1,793 | $1,771 | $2,278 |
| urban, 0 °C | **$813** | $1,235 | $1,458 | $1,523 | $1,497 | $1,988 |
| urban, −10 °C | $1,580 | **$1,474** | $1,797 | $1,725 | $1,725 | $2,458 |
| mountain, 25 °C | **$1,119** | $1,754 | $1,943 | $2,006 | $1,984 | $2,287 |
| mountain, 0 °C | **$847** | $1,423 | $1,649 | $1,708 | $1,691 | $2,022 |
| mountain, −10 °C | $2,062 | **$1,677** | $2,270 | $1,967 | $1,986 | $2,628 |

Braking energy captured at −10 °C:

| route | LFP-only | 2-bus hybrid | three-bus fixed | three-bus ring | three-bus steer |
|---|---|---|---|---|---|
| urban | 64% | **100%** | 92% | 100% | 100% |
| mountain | 70% | **99%** | 86% | 98% | 97% |

## 3. What it means

**1. You were right about where the LTO earns its place: cold braking.**

- At −10 °C the LFP can only accept about 15 kW, so a third of the braking energy goes to the
  friction brakes.
- The LTO catches almost all of it, and the hybrid becomes the cheapest option (−7% urban, −19%
  mountain).
- At 0 °C and above, the LFP accepts the braking itself, and the LTO's price premium and its
  converter make the hybrid cost more.
- **Spikes didn't matter in this test.** A 3C LFP pack covers the 47 kW peaks on its own, and no
  scenario needed to derate. Spike support would matter for a smaller, high-power pack.

**2. The three-bus design lost in every scenario, mixed or LFP-only.**

- **The mediator bus splits up the LFP's cold charge acceptance.** When the LTO fills up it has to
  drain into the LFP. In the 2-bus design all 10 LFP modules take that drain. In the three-bus
  design only the 3 mediators do, and in the cold they accept 3.9 kW between them. So the LTO
  stays full and braking is lost (fixed: 92% and 86%).
- **Rotation repairs part of what the split breaks.** Rotating fresh, emptier mediators in brings
  capture back to 98–100%. This is the first case where rotation clearly helps, through the
  "recovery" condition: a mediator's state saturates, and a rotation resets it. But the 2-bus
  design never has the problem in the first place.
- **The hardware isn't free.** Converters and selectors add $100–150 a year over the 2-bus hybrid.
- **LFP-only with rotating roles** ("anchors must sprint") cut LFP life by 15–25% against a plain
  pack, the same pattern as in frequency regulation.

**3. Steering keeps paying off.**

- With three-bus steering, the life spread across LFP modules dropped from 35–61% (ring rotation)
  to 18–23%.
- Per-module steering got the spread to 12–18%.
- But per-module converters cost more than they save in every scenario. Steering is worth doing
  where the control already exists, not worth buying converters for.

**Predictions vs results**

| | Prediction | Result |
|---|---|---|
| V1 | at 25 °C, LFP-only on one bus is cheapest | confirmed (it also wins at 0 °C) |
| V2 | in the cold, LTO architectures capture more braking and spare the LFP | confirmed at −10 °C; at 0 °C the LFP copes alone |
| V3 | three-bus steer gets close to per-module LFP life cheaply | rejected; the cheap 2-bus hybrid already matches per-module LFP life |
| V4 | LFP-only three-bus loses to a single bus | confirmed |
| V5 | 2-bus and three-bus fixed are close | rejected; three-bus fixed is worse because of the split |

## 4. Where the mediator idea could still earn its keep

In the cold, the scarce resource is **warm LFP charge acceptance**, and it is indivisible in a
practical sense: heating the whole pack is slow and expensive, but heating a few modules is not.

That suggests a concrete role for the mediators: **a small, heated mediator group** that acts as
the warm sponge the LTO drains into. Rotation then spreads the wear of being the heated, hard-working
group across all the LFP.

This fits the condition from [roles-and-cadence.md](roles-and-cadence.md) exactly: rotation pays
when a role is indivisible. It is untested. It needs a thermal model with heater power and
warm-up time.

**Other open threads:**

- **LTO sizing.** The 2 kWh of LTO lasts only 2–4 years because it cycles constantly. A larger LTO
  may be cheaper over its lifetime.
- **Spike threshold** and **sprinter target charge** are untuned.
- **Model inputs.** It needs real duty data, more seeds, and LFP cold-charging data in place of
  the napkin values.
