# Fleet rotation: 13 vehicles, 12 routes/day, 20 years, 10 seeds, shop 1 pack/day, fleet starts at mixed ages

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
| fixed | 36.2 | 0.6 | 7.1 | 2.14 | 2.2 | 0.2 | 12,113 |
| ring | 36.9 | 0.6 | 7.1 | 2.14 | 1.8 | 0.0 | 12,127 |
| steer_sync | 36.5 | 0.9 | 7.2 | 2.13 | 3.3 | 6.1 | 12,255 |
| steer_stagger | 36.3 | 0.6 | 7.1 | 2.14 | 2.1 | 1.5 | **12,108** |

## Replacement timeline, seed 0 (year of each replacement)

- **fixed**: 0.9, 0.9, 1.8, 1.9, 2.9, 3.0, 3.4, 3.5, 4.3, 4.4, 6.3, 6.5, 6.6, 7.6, 8.9, 9.2, 9.5, 9.8, 10.0, 10.1, 10.9, 11.2, 11.5, 12.7, 13.5, 13.8, 15.1, 15.4, 15.5, 16.1, 16.1, 16.5, 16.8, 18.3, 18.3, 18.5
- **ring**: 0.6, 1.0, 1.5, 2.1, 2.6, 3.2, 3.7, 3.8, 4.8, 4.8, 5.6, 5.7, 7.3, 8.0, 8.3, 8.5, 9.5, 9.8, 10.3, 10.7, 11.0, 11.1, 12.0, 12.1, 13.6, 13.9, 14.5, 15.1, 15.3, 16.0, 16.9, 17.2, 17.3, 17.4, 18.6, 19.1, 19.6
- **steer_sync**: 0.9, 1.2, 1.9, 2.5, 3.1, 3.5, 3.9, 4.2, 4.8, 4.9, 5.6, 5.6, 7.8, 8.6, 8.8, 8.9, 10.4, 10.4, 10.4, 10.7, 10.8, 10.8, 11.9, 11.9, 14.0, 14.9, 15.6, 15.9, 15.9, 16.9, 16.9, 16.9, 17.1, 17.7, 18.1, 18.6, 19.7
- **steer_stagger**: 0.6, 1.2, 1.9, 2.4, 3.0, 3.6, 4.1, 4.1, 5.0, 5.0, 5.6, 5.6, 7.4, 8.0, 8.5, 9.1, 9.7, 10.3, 10.8, 11.2, 11.5, 11.6, 11.6, 12.1, 12.9, 14.3, 14.9, 15.4, 16.0, 16.6, 17.2, 17.7, 18.0, 18.2, 18.6, 18.7, 18.9

## Days each vehicle spent on the hard route, seed 0

- **fixed**: min 0, max 7297 (of 7300 days)
- **ring**: min 2243, max 2248 (of 7300 days)
- **steer_sync**: min 1009, max 3787 (of 7300 days)
- **steer_stagger**: min 959, max 3558 (of 7300 days)
