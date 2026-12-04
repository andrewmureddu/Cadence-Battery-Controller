# Fleet rotation: 13 vehicles, 12 routes/day, 20 years, 10 seeds, shop 3 pack/day, aging knee 4 (cycling wear x5 at 80% SoH), fleet starts at mixed ages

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
| fixed | 43.2 | 0.3 | 6.1 | 2.43 | 2.3 | 0.1 | 14,419 |
| ring | 43.4 | 0.3 | 6.1 | 2.44 | 2.0 | 0.0 | 14,507 |
| steer_sync | 41.2 | 0.8 | 6.5 | 2.33 | 5.2 | 14.3 | 14,177 |
| steer_stagger | 41.6 | 0.6 | 6.3 | 2.37 | 2.7 | 3.3 | **14,100** |

## Replacement timeline, seed 0 (year of each replacement)

- **fixed**: 0.4, 0.9, 1.0, 1.1, 1.9, 2.1, 2.4, 2.5, 3.4, 3.4, 5.6, 5.6, 5.6, 6.1, 6.2, 7.2, 7.9, 8.2, 8.3, 8.8, 8.9, 9.4, 10.5, 11.1, 11.5, 11.5, 12.4, 12.5, 12.8, 13.4, 13.7, 13.9, 13.9, 15.7, 16.1, 16.5, 17.2, 17.2, 17.6, 17.7, 18.1, 19.7, 19.8
- **ring**: 0.3, 0.5, 0.8, 1.2, 1.6, 2.2, 2.8, 2.9, 3.8, 3.9, 4.7, 4.7, 6.3, 6.6, 6.6, 6.9, 7.6, 7.8, 8.4, 8.8, 9.2, 9.3, 9.9, 10.2, 11.6, 12.0, 12.2, 12.5, 12.8, 13.1, 14.0, 14.2, 14.6, 14.7, 15.8, 16.2, 16.5, 17.8, 18.0, 18.3, 18.4, 18.4, 19.2
- **steer_sync**: 0.8, 0.8, 1.6, 1.6, 2.6, 2.6, 3.4, 3.4, 4.3, 4.3, 5.0, 5.0, 7.5, 7.5, 7.6, 7.7, 8.6, 8.6, 8.6, 9.8, 9.8, 9.8, 10.7, 10.7, 13.4, 13.7, 13.7, 13.8, 13.8, 13.8, 13.8, 15.4, 15.4, 15.9, 17.2, 17.2, 17.6, 19.8, 19.8, 19.8, 19.8, 19.8, 19.8
- **steer_stagger**: 0.6, 1.0, 1.2, 2.1, 2.1, 3.1, 3.2, 3.4, 4.3, 4.3, 5.0, 5.0, 6.6, 7.1, 7.4, 7.4, 8.4, 8.4, 9.5, 9.5, 9.8, 10.3, 10.3, 11.2, 11.2, 12.8, 13.3, 13.3, 13.3, 14.5, 14.5, 15.5, 15.5, 16.0, 16.4, 16.4, 17.3, 17.4, 18.9, 19.3, 19.3, 19.6

## Days each vehicle spent on the hard route, seed 0

- **fixed**: min 0, max 7296 (of 7300 days)
- **ring**: min 2243, max 2249 (of 7300 days)
- **steer_sync**: min 923, max 3303 (of 7300 days)
- **steer_stagger**: min 1467, max 2985 (of 7300 days)
