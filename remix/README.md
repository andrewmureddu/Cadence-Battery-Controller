# Cadence Battery Controller, rederived

This is the floor that goes under the remixed scaffold. The rederived law lives in the [cadence-control-law](https://github.com/andrewmureddu/cadence-control-law) repository under `remix/`. The hardware idea is unchanged: an LFP bulk plus LTO sprinters. The controller is rebuilt from the rederived principle and run on **this repository's own stress-test traces** (the four `stress_*.csv` files).

Everything here comes from [`embodiment.py`](embodiment.py).

---

## The controller: one loop per timescale

```
every second:
    bulk      ← low-pass(load, τ_b = 60 s)                      # the slow part
    align     ← (mean sprinter SoC − 50%) × sprinter energy / τ_a  # τ_a = 10 min
    bulk      ← max(bulk − align, −bulk charge limit)           # the loop that re-centres
    sprint    ← load − bulk                                     # the fast part, plus any
                                                                # regen the bulk can't accept

    m         ← ceil(|sprint| / P_opt)                          # converters worth turning on
    on        ← the m fullest modules if discharging,
                the m emptiest if charging                      # rotation, with no schedule
    whatever the sprinters can't take goes back to the bulk;
    regen neither can accept is lost to the friction brakes
```

Three ideas from the law appear directly:

- **Roles are timescales.** The bulk takes the low-pass, the sprinters take the remainder, and alignment is not a third load. It's the slow loop that keeps the sprinters centred so they're ready for a burst in either direction.
- **Rotate only what can't be shared.** Each sprinter converter costs a fixed loss whenever it's on, so the controller runs only as many as the moment needs ($m^*$ from result 4 of the law).
- **Close the loop.** *Which* converters are on is decided by state of charge, so the duty rotates without any timetable.

## What it does on the repository's traces

The four traces (mountain grade plus three urban heatwave runs) are joined into one 3.25-hour run: mean 8.1 kW, peaks of 48 kW, regen dips to −34 kW. A duty day is two runs with a top-up to 90% between them: 6.5 duty-hours a day, 300 days a year.

### B1. Roles are timescales

![Roles are timescales](figures/B1_roles_are_timescales.png)

On a 45 kWh LFP bulk, the sprinters cut the bulk's peak from **1.07C to 0.81C** and its RMS from **0.44C to 0.30C**. Alignment holds the sprinters' average state of charge between **45% and 55%** for the whole run.

### B2. Rotation inside a class

![Rotate within class](figures/B2_rotate_within_class.png)

| Five LTO modules, same duty | Converter loss | Sprinter-class life | Budget used at end of life |
|---|---|---|---|
| All on, sharing equally | 674 kWh/yr | 11.4 yr | 100% |
| Shed by fixed priority | 367 kWh/yr | 6.4 yr | 47% |
| **Shed and rotate by SoC** | **367 kWh/yr** | **11.4 yr** | **100%** |

This is the law at module scale: rotation gets the wear of sharing with the losses of shedding. Fixed priority makes the fan, and module 1 wears at seven and a half times the pace of module 5.

### B3. Synchronized ageing is a sizing equation

![Sync is sizing](figures/B3_sync_is_sizing.png)

You can't rotate an LTO module into bulk duty, so the two classes reach end of life together only if they're *sized* to. Sprinter-class life barely depends on bulk size, and bulk life barely depends on sprinter size. Each bulk therefore has one sprinter size where the curves cross:

| LFP bulk (warm) | Synchronized sprinter class | Life at that point |
|---|---|---|
| 30 kWh | 3.6 kWh LTO | 4.9 yr |
| 45 kWh | 5.3 kWh LTO | 6.8 yr |
| 75 kWh | 7.7 kWh LTO | 9.3 yr |

That's roughly a tenth of the bulk's energy. The original 10× LFP + 5× LTO embodiment is in the same neighbourhood: its cost plots imply about 11 kWh of LTO on 75 kWh of LFP, a little above the synchronized 7.7 kWh. A different route lands near the same place.

### B4. A sprinter can only take the wear that lives at its timescale

![Wear spectrum](figures/B4_wear_spectrum.png)

This is the decisive picture for the floor. It splits a bulk-only pack's yearly wear by who *could* carry it instead:

- **calendar ageing:** nobody can take it,
- **the shift-long discharge:** only the bulk can take it,
- **minutes-scale swings:** a large sprinter class can take them,
- **seconds-scale bursts:** sprinters can take them.

With wear growing as DoD^1.3, so that shallow cycles are cheap, only **4–10%** of the bulk's wear lives where sprinters can reach. Perfect sprinters would lift a 45 kWh bulk from 6.6 to **7.1 years**. If every kWh of throughput counts the same (DoD^1), the reachable share is **18–27%**, and the 45 kWh bulk could go from 5.1 to 6.5 years. Either way, the ceiling is set by calendar ageing and the shift-long discharge, which no sprinter touches.

### B5. What a year of service costs

![Cost per service year](figures/B5_cost_per_service_year.png)

At $100/kWh LFP, $500/kWh LTO, $2,500 of controls and $0.20/kWh for lost energy, **the bulk alone is cheaper per year of service in every case tried on this duty**: $664–1,599/yr against $1,530–1,700/yr for the best ensemble. Cold weather nearly closes the gap. A cold 30 kWh LFP bulk capped at 0.3C charge throws away 55% of its regen. With 5 kWh of sprinters it keeps all of it and lasts 5.0 years instead of 4.0, at $1,669 per service year against $1,599 for the bulk alone.

So the rederived law has a sharp answer to *where does this floor pay?* It pays where the fast band holds most of what you lose:

- **High power, low energy:** duties whose peaks are many times their average, on a bulk sized for energy, such as hybrids, port and lifting equipment, very-frequent-stop buses, and grid frequency regulation.
- **Cold and regen-heavy** without pack heating, where the bulk can't accept charge quickly.
- **Throughput-dominated ageing** (DoD exponent near 1), where every shallow cycle the sprinters absorb counts.
- **Cheaper sprinters.** Ultracapacitors or future LTO prices change the sprinter column directly. Shared controls change the fixed cost.

B4 is the test to run first on any new duty: if the fast band holds a small share of the wear, no cadence can buy back much.

---

## Assumptions

| | LFP (bulk) | LTO (sprinters) |
|---|---|---|
| Cycles to end of life at 100% DoD | 4,000 | 15,000 |
| DoD exponent (cycles ∝ DoD^−k) | 1.3 | 1.1 |
| Extra wear per 1C above | 0.5 above 1C | 0.05 above 4C |
| Calendar life, no cycling | 15 yr | 25 yr |
| Max charge / discharge | 1C (0.3C near 0 °C) / 3C | 10C / 10C |
| Cost | $100/kWh | $500/kWh |

Other modelling choices:

- **Ageing.** Rainflow counting (ASTM E1049) with Miner's sum, cycle and calendar damage added.
- **Converters.** 60 W fixed loss when on, plus 1×10⁻⁶ W⁻¹·P² conduction loss.
- **Module modelling.** Within each class, modules share or rotate as described, so class-level ageing applies. B2 checks that by simulating the five sprinter modules one by one.
- **Not modelled.** Thermal dynamics, cell spread inside a module, internal-resistance losses, chemistry-specific fade shapes.

The parameters are round numbers in the usual published ranges, not fits to any product. Change them at the top of `embodiment.py`.

## Run it

```bash
python3 embodiment.py
```

Needs `numpy`, `pandas` and `matplotlib`. It takes about 15 seconds, writes `figures/` (including `B5_design_grid.csv`, every design in the sweep), and prints every number above.
