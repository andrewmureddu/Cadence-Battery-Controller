# Heated mediators: a warm, rotating sponge for cold braking

**Status:** napkin-level simulation. Ambient is −10 °C, and runs cover 3 consecutive days with one
seed, using the synthetic v0 drive traces. Prices, the thermal model and LFP cold-charge behaviour
are assumed values. To reproduce:

```
python3 experiments/vehicle_heated_mediators.py   # main grid, ~13 min
python3 experiments/heated_sensitivity.py         # setpoints and group size
```

Full tables:
[`vehicle_heated_mediators.md`](../experiments/results/vehicle_heated_mediators.md),
[`heated_sensitivity.md`](../experiments/results/heated_sensitivity.md).

---

## 1. The idea

**The scarce resource.** In the cold, what limits braking capture is LFP that is warm enough to
accept charge. Heating the whole pack is slow and costly; heating a few modules is fast and cheap.

**Heated mediator group.** A small group of mediators is kept warm. Braking, and the LTO's drain
when there is one, go to the group first. The cadence rotates which modules form the group.

**Resting modules absorb excess.** This was your suggestion. It is built in two ways:

1. **Warm modules keep absorbing after they leave the group.** They cool slowly (4 h time
   constant), so as resting anchors they still take braking for a while.
2. **Braking overflow goes into heaters, not friction brakes.** First it warms the current group,
   then the modules due to join it next. That energy would otherwise be lost, so it is free heat.

**Fair baseline.** Every variant heats its LFP to 5 °C before depot charging, using grid power, as
LFP packs do in the cold. The variants differ only in how they use heat on the road.

## 2. Results: total cost per year

Cost covers cells, power and heating hardware, and energy (friction braking, electrical losses,
heater and preheat energy).

| variant | urban, cold soak | urban, preheat | mountain, cold soak | mountain, preheat |
|---|---|---|---|---|
| LFP-only, no road heat | $1,651 | $1,651 | $2,039 | $2,039 |
| **LFP-only, whole-pack heat (10 °C)** | $1,549 | $1,532 | **$1,481** | **$1,464** |
| LFP-only, heated group (3 @ 20 °C), fixed | $1,572 | $1,551 | $2,150 | $2,178 |
| LFP-only, heated group, rotating | $1,728 | $1,712 | $1,876 | $1,893 |
| LFP-only, heated group, rotating + overflow heat | $1,723 | $1,712 | $1,816 | $1,817 |
| **mixed (LFP + LTO), 2-bus, no heat** | **$1,499** | **$1,499** | $1,731 | $1,731 |
| mixed, 2-bus, whole-pack heat | $1,862 | $1,891 | $2,060 | $2,056 |
| mixed, heated mediators, fixed | $1,915 | $1,897 | $2,081 | $2,071 |
| mixed, heated mediators, rotating (± overflow) | $2,057 | $2,066 | $2,257 | $2,244 |

**Sensitivity check** (mountain, cold soak, LFP-only):

| variant | braking captured | road heat kWh/day | LFP life (yr) | total $/yr |
|---|---|---|---|---|
| **whole pack @ 5 °C** | 100% | 5.3 | 9.9 | **$1,399** |
| whole pack @ 10 °C | 100% | 7.1 | 9.9 | $1,481 |
| whole pack @ 15 °C | 100% | 8.7 | 9.8 | $1,583 |
| group of 3 @ 20 °C, rotating + overflow | 99% | 3.2 | 8.2 | $1,816 |
| group of 5 @ 15 °C, rotating + overflow | 100% | 4.0 | 8.7 | $1,829 |
| group of 5 @ 20 °C, rotating + overflow | 100% | 4.9 | 8.5 | $1,902 |

## 3. What it means

**1. Heat can do the LTO's cold-braking job.**

- Warming the whole LFP pack a little captures 100% of braking and cuts cold-charging wear (from
  17–29% of LFP wear to 6–8%).
- On the mountain route it is the cheapest option overall: $1,399–1,481/yr against $1,731 for the
  LFP + LTO hybrid.
- On the urban route the unheated hybrid stays narrowly cheapest ($1,499 against $1,532–1,549).
- Doing both, LTO *and* heating, is paying twice. In the mixed pack, every heated variant costs
  more than the unheated hybrid.

**2. Your resting-module and rotation ideas work, exactly where the group saturates.**

On the mountain, a fixed heated group of 3 fills up on long descents (its modules reach their
charge ceiling) and captures only 81–82% of braking.

| Step added | Braking captured | Cost/yr |
|---|---|---|
| fixed group | 81–82% | $2,150 |
| + rotation (fresh modules join, warm ones keep absorbing while resting) | 97–98% | $1,876 |
| + overflow into heaters (0.5–0.6 kWh/day of braking that would have been lost) | 99% | $1,816 |

That is 16% cheaper than the fixed group. This is the clearest benefit the cadence has shown in any
experiment so far: rotation resets a role whose state has saturated.

On the urban route nothing saturates, so rotation only adds hardware and heater energy (+10%).

**3. But warming everyone a little beats warming a few a lot.**

| | Whole pack | Heated group |
|---|---|---|
| Heater energy | more (5.3 vs 3.2 kWh/day) | less |
| Total charge acceptance at that energy | about 2× | about half |
| How braking wear is spread | across all 15 modules | concentrated on the group: deeper cycles, higher C-rates |
| LFP life | 9.9 yr | 8.2–8.7 yr |
| Extra hardware | none | converter + selectors + thermal separation |

A larger, cooler group (5 @ 15 °C) didn't change the picture. It is the same lesson as frequency
regulation and the three-bus test: **when the resource can be shared, sharing beats splitting.**
This time the resource is heat.

**Predictions vs results**

| | Prediction | Result |
|---|---|---|
| H1 | whole-pack heating is eaten up by heater energy; the group is more efficient | half right: the group uses about half the heater energy, but whole-pack heating wins overall |
| H2 | a heated LFP group gets close to the LTO hybrid more cheaply | close on urban ($1,572 vs $1,499); on the mountain the group loses, but whole-pack heating beats the hybrid |
| H3 | heated mediators help the mixed pack modestly | rejected: +25–40% cost |
| H4 | rotation costs heater energy but raises capture | confirmed where the group saturates (mountain); a net cost where it doesn't (urban) |
| H5 | overflow heat cuts heater draw, most on the mountain | confirmed but small: 0.5–0.6 kWh/day |
| H6 | depot preheat shrinks the differences | slightly; the ranking is unchanged |

## 4. Caveats

- **No heat flows between modules.** This *favours* the heated group, since in a real shared
  cooling plate the group's heat would leak to its neighbours. That leak, though, is also a cheap
  way to warm the whole pack.
- **The cold-charging wear model drives much of the benefit of heating.** It is a napkin
  assumption (about 3× wear when charging at the limit at −10 °C) and needs real LFP data.
- **The thermal values** (7.5 kJ/K per kWh, 4 h cooling time constant, 3 kW heater) and **prices**
  are assumed.
- **The results cover 3 days, one seed, and synthetic drive traces.**

## 5. Where this leaves the cadence idea

Across four experiments, the pattern is consistent:

| Lever | Verdict |
|---|---|
| **Steering** (giving harder duty to healthier modules) | always helps; cheap where the control already exists |
| **Rotation** | helps only when a role's state saturates and rotating resets it (heated group on long descents, three-bus mediators in the cold); otherwise sharing the load or heat across every module wins |
| **Specialized hardware roles** (LTO sprinters) | earn their place when the base chemistry truly can't do the job; in the cold, cheap heat is a strong rival |

**Promising next directions:**

1. **Fleet-level rotation.** Vehicles, not modules, take turns on the hard routes (mountain vs
   urban). Each vehicle is an indivisible unit, which is the condition where rotation wins.
2. **Cheaper LTO.** Find the LTO price, and the climate, at which the hybrid beats a heated LFP
   pack.
3. **Real data.** Real cold-charging degradation curves and real fleet duty cycles.
