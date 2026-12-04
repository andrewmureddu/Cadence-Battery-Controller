# Vehicle duty, three-bus experiment: 6 h driving/day, seed 1, rotation every 1 h

Drive traces are the v0 synthetic traces (drive + HVAC). Prices and the LFP cold-charge limits are napkin values. Yearly costs assume this day repeats 365 times.

## urban, pack at 25 C

| architecture | braking captured | LFP life mean / first (yr) | LFP spread | LTO life (yr) | derate kWh/day | cells $/yr | hardware $/yr | energy lost $/yr | **total $/yr** |
|---|---|---|---|---|---|---|---|---|---|
| LFP-only, single bus | 100% | 6.9 / 6.2 | 19% | - | 0.0 | 1,094 | 0 | 17 | **1,111** |
| LFP-only, per-module, steered | 100% | 6.7 / 6.2 | 16% | - | 0.0 | 1,115 | 750 | 413 | 2,278 |
| LFP-only, three-bus ring (all rotate) | 100% | 5.1 / 4.6 | 25% | - | 0.0 | 1,478 | 296 | 319 | 2,092 |
| mixed, 2-bus hybrid | 100% | 6.5 / 5.8 | 19% | 4 | 0.0 | 1,294 | 133 | 117 | 1,544 |
| mixed, three-bus fixed | 100% | 6.4 / 5.8 | 18% | 4 | 0.0 | 1,306 | 233 | 194 | 1,734 |
| mixed, three-bus ring (LFP rotate) | 100% | 6.4 / 5.4 | 35% | 4 | 0.0 | 1,305 | 275 | 213 | 1,793 |
| mixed, three-bus steer, rest bus | 100% | 6.4 / 5.3 | 28% | 4 | 0.0 | 1,306 | 275 | 190 | 1,771 |
| mixed, per-module, steered | 100% | 6.4 / 5.8 | 14% | 4 | 0.0 | 1,309 | 783 | 405 | 2,498 |

## urban, pack at 0 C

| architecture | braking captured | LFP life mean / first (yr) | LFP spread | LTO life (yr) | derate kWh/day | cells $/yr | hardware $/yr | energy lost $/yr | **total $/yr** |
|---|---|---|---|---|---|---|---|---|---|
| LFP-only, single bus | 100% | 9.5 / 8.6 | 19% | - | 0.0 | 796 | 0 | 17 | **813** |
| LFP-only, per-module, steered | 100% | 9.1 / 8.4 | 14% | - | 0.0 | 825 | 750 | 413 | 1,988 |
| LFP-only, three-bus ring (all rotate) | 100% | 6.7 / 5.8 | 38% | - | 0.0 | 1,134 | 296 | 270 | 1,699 |
| mixed, 2-bus hybrid | 100% | 8.9 / 8.1 | 19% | 4 | 0.0 | 985 | 133 | 117 | 1,235 |
| mixed, three-bus fixed | 100% | 8.4 / 7.7 | 18% | 4 | 0.0 | 1,030 | 233 | 194 | 1,458 |
| mixed, three-bus ring (LFP rotate) | 100% | 8.5 / 6.8 | 50% | 4 | 0.0 | 1,035 | 275 | 213 | 1,523 |
| mixed, three-bus steer, rest bus | 100% | 8.6 / 7.3 | 22% | 4 | 0.0 | 1,014 | 275 | 208 | 1,497 |
| mixed, per-module, steered | 100% | 8.6 / 7.9 | 13% | 4 | 0.0 | 1,009 | 783 | 405 | 2,197 |

## urban, pack at -10 C

| architecture | braking captured | LFP life mean / first (yr) | LFP spread | LTO life (yr) | derate kWh/day | cells $/yr | hardware $/yr | energy lost $/yr | **total $/yr** |
|---|---|---|---|---|---|---|---|---|---|
| LFP-only, single bus | 64% | 6.8 / 6.2 | 19% | - | 0.0 | 1,105 | 0 | 475 | 1,580 |
| LFP-only, per-module, steered | 64% | 6.5 / 6.0 | 15% | - | 0.0 | 1,148 | 750 | 884 | 2,783 |
| LFP-only, three-bus ring (all rotate) | 64% | 5.8 / 4.9 | 46% | - | 0.0 | 1,310 | 296 | 713 | 2,319 |
| mixed, 2-bus hybrid | 100% | 6.7 / 6.1 | 19% | 4 | 0.0 | 1,224 | 133 | 117 | **1,474** |
| mixed, three-bus fixed | 92% | 6.5 / 5.9 | 18% | 4 | 0.0 | 1,257 | 233 | 307 | 1,797 |
| mixed, three-bus ring (LFP rotate) | 100% | 6.6 / 5.4 | 37% | 4 | 0.0 | 1,243 | 275 | 206 | 1,725 |
| mixed, three-bus steer, rest bus | 100% | 6.6 / 5.6 | 23% | 4 | 0.0 | 1,248 | 275 | 202 | 1,725 |
| mixed, per-module, steered | 99% | 6.4 / 6.0 | 13% | 4 | 0.0 | 1,262 | 783 | 413 | 2,458 |

## mountain, pack at 25 C

| architecture | braking captured | LFP life mean / first (yr) | LFP spread | LTO life (yr) | derate kWh/day | cells $/yr | hardware $/yr | energy lost $/yr | **total $/yr** |
|---|---|---|---|---|---|---|---|---|---|
| LFP-only, single bus | 100% | 6.9 / 6.2 | 19% | - | 0.0 | 1,096 | 0 | 23 | **1,119** |
| LFP-only, per-module, steered | 100% | 6.7 / 6.1 | 16% | - | 0.0 | 1,116 | 750 | 420 | 2,287 |
| LFP-only, three-bus ring (all rotate) | 100% | 5.0 / 4.2 | 41% | - | 0.0 | 1,525 | 296 | 318 | 2,139 |
| mixed, 2-bus hybrid | 100% | 7.0 / 6.2 | 19% | 2 | 0.0 | 1,462 | 133 | 159 | 1,754 |
| mixed, three-bus fixed | 100% | 6.9 / 5.7 | 40% | 2 | 0.0 | 1,489 | 233 | 221 | 1,943 |
| mixed, three-bus ring (LFP rotate) | 100% | 6.9 / 5.5 | 40% | 2 | 0.0 | 1,478 | 275 | 253 | 2,006 |
| mixed, three-bus steer, rest bus | 100% | 6.9 / 6.1 | 22% | 2 | 0.0 | 1,479 | 275 | 230 | 1,984 |
| mixed, per-module, steered | 100% | 6.9 / 6.3 | 16% | 2 | 0.0 | 1,475 | 783 | 429 | 2,687 |

## mountain, pack at 0 C

| architecture | braking captured | LFP life mean / first (yr) | LFP spread | LTO life (yr) | derate kWh/day | cells $/yr | hardware $/yr | energy lost $/yr | **total $/yr** |
|---|---|---|---|---|---|---|---|---|---|
| LFP-only, single bus | 100% | 9.1 / 8.3 | 19% | - | 0.0 | 824 | 0 | 23 | **847** |
| LFP-only, per-module, steered | 100% | 8.8 / 8.1 | 15% | - | 0.0 | 852 | 750 | 420 | 2,022 |
| LFP-only, three-bus ring (all rotate) | 100% | 7.0 / 5.8 | 48% | - | 0.0 | 1,079 | 296 | 275 | 1,650 |
| mixed, 2-bus hybrid | 100% | 10.2 / 9.2 | 19% | 2 | 0.0 | 1,131 | 133 | 159 | 1,423 |
| mixed, three-bus fixed | 100% | 9.7 / 7.5 | 61% | 2 | 0.0 | 1,195 | 233 | 221 | 1,649 |
| mixed, three-bus ring (LFP rotate) | 100% | 9.8 / 6.9 | 61% | 2 | 0.0 | 1,180 | 275 | 253 | 1,708 |
| mixed, three-bus steer, rest bus | 100% | 9.7 / 8.5 | 18% | 2 | 0.0 | 1,169 | 275 | 248 | 1,691 |
| mixed, per-module, steered | 100% | 9.9 / 9.3 | 12% | 2 | 0.0 | 1,150 | 783 | 429 | 2,363 |

## mountain, pack at -10 C

| architecture | braking captured | LFP life mean / first (yr) | LFP spread | LTO life (yr) | derate kWh/day | cells $/yr | hardware $/yr | energy lost $/yr | **total $/yr** |
|---|---|---|---|---|---|---|---|---|---|
| LFP-only, single bus | 70% | 6.3 / 5.7 | 19% | - | 0.0 | 1,197 | 0 | 865 | 2,062 |
| LFP-only, per-module, steered | 70% | 6.1 / 5.6 | 14% | - | 0.0 | 1,238 | 750 | 1,287 | 3,274 |
| LFP-only, three-bus ring (all rotate) | 70% | 5.7 / 4.9 | 27% | - | 0.0 | 1,330 | 296 | 1,115 | 2,741 |
| mixed, 2-bus hybrid | 99% | 7.6 / 6.9 | 19% | 2 | 0.0 | 1,345 | 133 | 199 | **1,677** |
| mixed, three-bus fixed | 86% | 7.2 / 5.6 | 60% | 2 | 0.0 | 1,429 | 233 | 608 | 2,270 |
| mixed, three-bus ring (LFP rotate) | 98% | 7.2 / 5.9 | 38% | 2 | 0.0 | 1,396 | 275 | 297 | 1,967 |
| mixed, three-bus steer, rest bus | 97% | 7.1 / 6.7 | 20% | 2 | 0.0 | 1,402 | 275 | 308 | 1,986 |
| mixed, per-module, steered | 99% | 7.4 / 6.7 | 18% | 2 | 0.0 | 1,374 | 783 | 470 | 2,628 |
