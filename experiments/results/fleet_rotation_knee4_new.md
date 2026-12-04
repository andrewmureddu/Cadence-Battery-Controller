# Fleet rotation: 13 vehicles, 12 routes/day, 20 years, 10 seeds, shop 1 pack/day, aging knee 4 (cycling wear x5 at 80% SoH), fleet starts all new

## Route table (from the per-second simulator, v0 synthetic traces, pack at 25 C)

| route | life used per year if driven daily: SoH 100% / 90% / 80% | can do it down to SoH |
|---|---|---|
| hard | 0.147 / 0.155 / 0.431 | 0.79 |
| medium | 0.147 / 0.156 / 0.437 | any |
| easy | 0.121 / 0.124 / 0.248 | any |
| rest | 0.099 / 0.099 / 0.099 | any |

## Fleet results (mean over seeds)

| policy | pack replacements | first replacement (yr) | mean pack life (yr) | pack life used per year | biggest wave (replacements in 30 days) | routes failed | **cost $/yr** |
|---|---|---|---|---|---|---|---|
| fixed | 34.1 | 4.9 | 6.1 | 2.06 | 2.8 | 0.0 | **11,443** |
| ring | 38.5 | 5.4 | 6.1 | 2.09 | 3.1 | 0.6 | 11,819 |
| steer_sync | 38.6 | 6.1 | 6.2 | 2.08 | 12.3 | 170.3 | 18,514 |
| steer_stagger | 37.3 | 5.0 | 6.2 | 2.07 | 7.0 | 22.7 | 12,477 |

## Replacement timeline, seed 0 (year of each replacement)

- **fixed**: 4.9, 5.0, 5.0, 5.4, 5.6, 5.6, 5.8, 5.9, 6.4, 7.0, 7.1, 7.2, 10.3, 10.6, 10.7, 10.8, 10.9, 11.2, 11.2, 11.4, 12.1, 12.7, 13.3, 13.7, 15.3, 15.4, 15.6, 15.9, 16.1, 16.3, 16.6, 16.9, 18.4, 19.1
- **ring**: 5.4, 5.5, 5.6, 5.6, 5.9, 6.1, 6.1, 6.1, 6.2, 6.3, 6.5, 6.5, 6.6, 11.4, 11.6, 11.7, 11.8, 11.9, 11.9, 12.0, 12.1, 12.2, 12.3, 12.3, 13.1, 13.4, 17.0, 17.3, 17.5, 17.5, 17.6, 17.6, 17.7, 17.9, 18.3, 18.9, 19.1, 19.4, 19.9
- **steer_sync**: 6.0, 6.0, 6.0, 6.0, 6.0, 6.0, 6.0, 6.0, 6.0, 6.0, 6.1, 6.1, 6.1, 12.1, 12.1, 12.1, 12.1, 12.1, 12.1, 12.1, 12.1, 12.1, 12.2, 12.2, 12.5, 12.5, 18.1, 18.1, 18.1, 18.1, 18.1, 18.1, 18.1, 18.1, 18.2, 18.2, 18.2, 18.9, 18.9
- **steer_stagger**: 4.8, 5.0, 5.1, 5.4, 5.6, 5.8, 5.8, 5.9, 6.4, 6.9, 6.9, 7.3, 8.5, 11.7, 11.7, 11.7, 11.8, 11.8, 11.8, 11.8, 12.0, 12.2, 13.0, 13.2, 13.2, 14.6, 17.7, 17.7, 17.7, 17.7, 17.7, 17.7, 17.7, 17.8, 18.3, 19.0, 19.1, 19.4

## Days each vehicle spent on the hard route, seed 0

- **fixed**: min 0, max 7297 (of 7300 days)
- **ring**: min 2244, max 2249 (of 7300 days)
- **steer_sync**: min 742, max 3380 (of 7300 days)
- **steer_stagger**: min 690, max 4760 (of 7300 days)
