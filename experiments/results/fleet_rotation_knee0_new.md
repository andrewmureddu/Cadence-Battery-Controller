# Fleet rotation: 13 vehicles, 12 routes/day, 20 years, 10 seeds, shop 1 pack/day, fleet starts all new

## Route table (from the per-second simulator, v0 synthetic traces, pack at 25 C)

| route | life used per year if driven daily: SoH 100% / 90% / 80% | can do it down to SoH |
|---|---|---|
| hard | 0.147 / 0.155 / 0.166 | 0.79 |
| medium | 0.147 / 0.156 / 0.167 | any |
| easy | 0.121 / 0.124 / 0.129 | any |
| rest | 0.099 / 0.099 / 0.099 | any |

## Fleet results (mean over seeds)

| policy | pack replacements | first replacement (yr) | mean pack life (yr) | pack life used per year | biggest wave (replacements in 30 days) | routes failed | **cost $/yr** |
|---|---|---|---|---|---|---|---|
| fixed | 31.3 | 5.8 | 7.1 | 1.83 | 2.3 | 0.0 | 9,615 |
| ring | 27.5 | 6.3 | 7.1 | 1.83 | 2.9 | 0.2 | **9,528** |
| steer_sync | 26.0 | 7.1 | 7.2 | 1.82 | 12.1 | 111.4 | 13,894 |
| steer_stagger | 26.0 | 5.9 | 7.2 | 1.82 | 4.1 | 2.6 | 9,553 |

## Replacement timeline, seed 0 (year of each replacement)

- **fixed**: 5.8, 5.9, 5.9, 6.4, 6.6, 6.6, 6.8, 6.9, 7.2, 7.8, 8.0, 8.1, 10.7, 12.1, 12.5, 12.7, 12.9, 13.1, 13.2, 13.5, 14.3, 14.3, 15.0, 15.4, 17.2, 18.0, 18.7, 18.7, 18.9, 19.2, 19.5, 19.9
- **ring**: 6.3, 6.4, 6.5, 6.5, 6.9, 7.0, 7.0, 7.1, 7.2, 7.3, 7.5, 7.5, 7.6, 13.3, 13.5, 13.5, 13.6, 13.8, 13.8, 13.9, 14.0, 14.2, 14.2, 14.3, 15.2, 15.5, 19.7
- **steer_sync**: 7.0, 7.0, 7.0, 7.0, 7.0, 7.0, 7.0, 7.0, 7.0, 7.0, 7.0, 7.0, 7.0, 14.0, 14.0, 14.0, 14.0, 14.0, 14.0, 14.1, 14.1, 14.1, 14.1, 14.1, 14.5, 14.5
- **steer_stagger**: 5.7, 5.9, 6.1, 6.4, 6.6, 6.8, 6.8, 6.9, 7.3, 7.8, 7.9, 8.3, 9.2, 13.5, 13.5, 13.6, 13.8, 13.8, 13.8, 13.8, 13.9, 14.1, 14.3, 14.5, 15.2, 16.0

## Days each vehicle spent on the hard route, seed 0

- **fixed**: min 0, max 7297 (of 7300 days)
- **ring**: min 2244, max 2249 (of 7300 days)
- **steer_sync**: min 880, max 3674 (of 7300 days)
- **steer_stagger**: min 183, max 4569 (of 7300 days)
