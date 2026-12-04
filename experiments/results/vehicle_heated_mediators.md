# Heated mediators, ambient -10 C: 6 h driving/day, 3 days, seed 1, rotation every 1 h

v0 synthetic drive traces; napkin prices, thermal and cold-charge values. Every variant heats its LFP to 5 C before depot charging (grid power). Per-day values are averages over the simulated days; yearly costs assume 365 such days.

## urban, cold soak

| variant | braking captured | road heat kWh/day | depot heat kWh/day | preheat kWh/day | overflow into heat kWh/day | LFP life mean / first (yr) | LFP spread | cold-charge share of LFP wear | LTO life (yr) | depot charge h | cells $/yr | hardware $/yr | energy $/yr | **total $/yr** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LFP-only, no heat | 68% | 0.0 | 5.3 | 0.0 | 0.00 | 9.4 / 8.5 | 21% | 17% | - | 5.7 | 803 | 38 | 810 | 1,651 |
| LFP-only, whole-pack heat | 99% | 7.1 | 2.5 | 0.0 | 0.00 | 9.6 / 8.8 | 21% | 7% | - | 5.6 | 782 | 38 | 730 | 1,549 |
| LFP-only, heated group, fixed | 100% | 2.1 | 4.4 | 0.0 | 0.00 | 9.4 / 7.5 | 32% | 7% | - | 5.4 | 807 | 178 | 586 | 1,572 |
| LFP-only, heated group, rotating | 100% | 3.6 | 3.8 | 0.0 | 0.00 | 9.5 / 8.5 | 20% | 6% | - | 5.5 | 790 | 271 | 668 | 1,728 |
| LFP-only, heated group, rotating + overflow heat | 100% | 3.6 | 3.8 | 0.0 | 0.03 | 9.5 / 8.5 | 20% | 6% | - | 5.5 | 789 | 271 | 663 | 1,723 |
| mixed, 2-bus, no heat | 100% | 0.0 | 4.4 | 0.0 | 0.00 | 10.1 / 9.1 | 20% | 7% | 4 | 5.2 | 899 | 162 | 437 | **1,499** |
| mixed, 2-bus, whole-pack heat | 100% | 6.3 | 2.1 | 0.0 | 0.00 | 9.3 / 8.4 | 18% | 6% | 4 | 5.4 | 969 | 162 | 731 | 1,862 |
| mixed, heated mediators, fixed | 100% | 2.9 | 3.6 | 0.0 | 0.00 | 9.4 / 8.1 | 26% | 6% | 4 | 5.5 | 967 | 270 | 678 | 1,915 |
| mixed, heated mediators, rotating | 100% | 4.9 | 2.7 | 0.0 | 0.00 | 9.2 / 8.3 | 19% | 7% | 4 | 5.5 | 980 | 329 | 748 | 2,057 |
| mixed, heated mediators, rotating + overflow heat | 100% | 4.9 | 2.7 | 0.0 | 0.00 | 9.2 / 8.3 | 19% | 7% | 4 | 5.5 | 980 | 329 | 748 | 2,057 |

## urban, depot preheat

| variant | braking captured | road heat kWh/day | depot heat kWh/day | preheat kWh/day | overflow into heat kWh/day | LFP life mean / first (yr) | LFP spread | cold-charge share of LFP wear | LTO life (yr) | depot charge h | cells $/yr | hardware $/yr | energy $/yr | **total $/yr** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LFP-only, no heat | 68% | 0.0 | 5.3 | 0.0 | 0.00 | 9.4 / 8.5 | 21% | 17% | - | 5.7 | 803 | 38 | 810 | 1,651 |
| LFP-only, whole-pack heat | 100% | 4.5 | 2.4 | 3.1 | 0.00 | 10.0 / 9.1 | 21% | 6% | - | 5.3 | 751 | 38 | 743 | 1,532 |
| LFP-only, heated group, fixed | 100% | 1.2 | 4.4 | 0.9 | 0.00 | 9.5 / 8.0 | 26% | 7% | - | 5.3 | 797 | 178 | 575 | 1,551 |
| LFP-only, heated group, rotating | 100% | 2.8 | 3.8 | 0.9 | 0.00 | 9.6 / 8.6 | 20% | 5% | - | 5.4 | 781 | 271 | 661 | 1,712 |
| LFP-only, heated group, rotating + overflow heat | 100% | 2.8 | 3.8 | 0.9 | 0.00 | 9.6 / 8.6 | 20% | 5% | - | 5.4 | 781 | 271 | 661 | 1,712 |
| mixed, 2-bus, no heat | 100% | 0.0 | 4.4 | 0.0 | 0.00 | 10.1 / 9.1 | 20% | 7% | 4 | 5.2 | 899 | 162 | 437 | **1,499** |
| mixed, 2-bus, whole-pack heat | 100% | 4.0 | 2.1 | 2.7 | 0.00 | 9.3 / 8.3 | 18% | 6% | 4 | 5.3 | 974 | 162 | 755 | 1,891 |
| mixed, heated mediators, fixed | 100% | 1.8 | 3.5 | 1.2 | 0.00 | 9.4 / 8.1 | 26% | 6% | 4 | 5.4 | 952 | 270 | 676 | 1,897 |
| mixed, heated mediators, rotating | 100% | 3.8 | 2.7 | 1.2 | 0.00 | 9.2 / 8.2 | 19% | 7% | 4 | 5.5 | 983 | 329 | 754 | 2,066 |
| mixed, heated mediators, rotating + overflow heat | 100% | 3.8 | 2.7 | 1.2 | 0.00 | 9.2 / 8.2 | 19% | 7% | 4 | 5.5 | 983 | 329 | 754 | 2,066 |

## mountain, cold soak

| variant | braking captured | road heat kWh/day | depot heat kWh/day | preheat kWh/day | overflow into heat kWh/day | LFP life mean / first (yr) | LFP spread | cold-charge share of LFP wear | LTO life (yr) | depot charge h | cells $/yr | hardware $/yr | energy $/yr | **total $/yr** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LFP-only, no heat | 75% | 0.0 | 4.9 | 0.0 | 0.00 | 8.1 / 7.4 | 21% | 29% | - | 5.0 | 925 | 38 | 1,077 | 2,039 |
| LFP-only, whole-pack heat | 100% | 7.1 | 1.9 | 0.0 | 0.00 | 9.9 / 9.0 | 22% | 8% | - | 4.5 | 761 | 38 | 683 | **1,481** |
| LFP-only, heated group, fixed | 82% | 2.1 | 4.1 | 0.0 | 0.00 | 8.1 / 7.2 | 19% | 16% | - | 4.9 | 926 | 178 | 1,046 | 2,150 |
| LFP-only, heated group, rotating | 98% | 3.5 | 3.2 | 0.0 | 0.00 | 8.2 / 7.1 | 27% | 8% | - | 4.5 | 920 | 271 | 686 | 1,876 |
| LFP-only, heated group, rotating + overflow heat | 99% | 3.2 | 3.1 | 0.0 | 0.51 | 8.2 / 7.1 | 28% | 8% | - | 4.5 | 923 | 271 | 622 | 1,816 |
| mixed, 2-bus, no heat | 99% | 0.0 | 3.9 | 0.0 | 0.00 | 11.0 / 10.0 | 20% | 13% | 2 | 4.2 | 1,093 | 162 | 475 | 1,731 |
| mixed, 2-bus, whole-pack heat | 100% | 6.3 | 1.7 | 0.0 | 0.00 | 10.2 / 9.3 | 20% | 6% | 2 | 4.6 | 1,150 | 162 | 747 | 2,060 |
| mixed, heated mediators, fixed | 100% | 2.9 | 3.1 | 0.0 | 0.00 | 10.5 / 8.7 | 41% | 6% | 2 | 4.5 | 1,140 | 270 | 671 | 2,081 |
| mixed, heated mediators, rotating | 100% | 4.9 | 2.2 | 0.0 | 0.00 | 10.1 / 8.7 | 27% | 6% | 2 | 4.6 | 1,165 | 329 | 762 | 2,257 |
| mixed, heated mediators, rotating + overflow heat | 100% | 4.9 | 2.2 | 0.0 | 0.00 | 10.1 / 8.7 | 27% | 6% | 2 | 4.6 | 1,165 | 329 | 762 | 2,257 |

## mountain, depot preheat

| variant | braking captured | road heat kWh/day | depot heat kWh/day | preheat kWh/day | overflow into heat kWh/day | LFP life mean / first (yr) | LFP spread | cold-charge share of LFP wear | LTO life (yr) | depot charge h | cells $/yr | hardware $/yr | energy $/yr | **total $/yr** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LFP-only, no heat | 75% | 0.0 | 4.9 | 0.0 | 0.00 | 8.1 / 7.4 | 21% | 29% | - | 5.0 | 925 | 38 | 1,077 | 2,039 |
| LFP-only, whole-pack heat | 100% | 4.4 | 1.8 | 3.1 | 0.00 | 10.3 / 9.4 | 22% | 6% | - | 4.2 | 728 | 38 | 698 | **1,464** |
| LFP-only, heated group, fixed | 81% | 1.2 | 4.1 | 0.9 | 0.00 | 8.2 / 7.2 | 22% | 16% | - | 4.9 | 923 | 178 | 1,077 | 2,178 |
| LFP-only, heated group, rotating | 97% | 2.6 | 3.2 | 0.9 | 0.00 | 8.3 / 7.2 | 26% | 8% | - | 4.4 | 913 | 271 | 709 | 1,893 |
| LFP-only, heated group, rotating + overflow heat | 99% | 2.3 | 3.1 | 0.9 | 0.64 | 8.2 / 7.1 | 28% | 8% | - | 4.4 | 917 | 271 | 629 | 1,817 |
| mixed, 2-bus, no heat | 99% | 0.0 | 3.9 | 0.0 | 0.00 | 11.0 / 10.0 | 20% | 13% | 2 | 4.2 | 1,093 | 162 | 475 | 1,731 |
| mixed, 2-bus, whole-pack heat | 100% | 4.0 | 1.6 | 2.7 | 0.00 | 10.6 / 9.6 | 20% | 6% | 2 | 4.4 | 1,131 | 162 | 762 | 2,056 |
| mixed, heated mediators, fixed | 100% | 1.8 | 3.0 | 1.2 | 0.00 | 10.6 / 8.7 | 47% | 6% | 2 | 4.4 | 1,132 | 270 | 668 | 2,071 |
| mixed, heated mediators, rotating | 100% | 3.8 | 2.2 | 1.2 | 0.00 | 10.2 / 8.9 | 27% | 6% | 2 | 4.5 | 1,153 | 329 | 762 | 2,244 |
| mixed, heated mediators, rotating + overflow heat | 100% | 3.8 | 2.2 | 1.2 | 0.00 | 10.2 / 8.9 | 27% | 6% | 2 | 4.5 | 1,153 | 329 | 762 | 2,244 |
