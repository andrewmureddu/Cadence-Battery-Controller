# LFP + LTO vs LFP-only (equal cost): 5 days, seed 1, rotation every 2 h, service 1000 kW, LFP gamma 0.1

Signal is SYNTHETIC (see cadence/signals.py). Mixed pool: anchors 7 LFP, mediators 3 LFP, sprinters 5 LTO at start.

| policy | replacement cost $/year (k=1.3) |
|---|---|
| LFP-only, share | 14,110 |
| mixed, share | 14,870 |
| mixed, fixed roles | 23,042 |
| mixed, ring within class | 23,006 |
| mixed, ring across classes | 24,164 |
| mixed, steer within class | 23,158 |

Projected years to end of life (mean / first unit / spread), all units:

| policy | k=1.0: mean / first / spread | k=1.3: mean / first / spread | k=2.0: mean / first / spread |
|---|---|---|---|
| LFP-only, share | 5.6 / 5.0 / 19% | 8.5 / 7.7 / 19% | 13.5 / 12.2 / 19% |
| mixed, share | 6.7 / 3.6 / 143% | 9.3 / 5.4 / 129% | 13.2 / 8.5 / 109% |
| mixed, fixed roles | 3.9 / 1.5 / 132% | 6.9 / 2.6 / 172% | 10.9 / 5.4 / 163% |
| mixed, ring within class | 3.7 / 2.2 / 119% | 6.8 / 3.3 / 164% | 10.9 / 5.4 / 163% |
| mixed, ring across classes | 3.6 / 2.1 / 118% | 5.3 / 3.2 / 109% | 7.7 / 4.8 / 102% |
| mixed, steer within class | 3.7 / 2.3 / 117% | 6.8 / 3.6 / 161% | 10.8 / 5.3 / 165% |

| policy | unit throughput / demand | internal circulation % | losses % of demand | unserved kWh | steps reallocated | max temp C | wear split cycle/C-rate/cal (k=1.3) |
|---|---|---|---|---|---|---|---|
| LFP-only, share | 1.02x | 0.0 | 2.57 | 0.0 | 0.0% | 25.7 | 57/1/42 % |
| mixed, share | 1.01x | 0.0 | 2.66 | 87.0 | 0.8% | 26.3 | 64/2/34 % |
| mixed, fixed roles | 1.75x | 37.0 | 4.07 | 93.0 | 5.7% | 29.1 | 70/8/22 % |
| mixed, ring within class | 1.74x | 36.3 | 4.03 | 91.8 | 13.9% | 29.0 | 70/8/23 % |
| mixed, ring across classes | 1.67x | 33.0 | 3.96 | 91.4 | 21.6% | 31.4 | 69/9/22 % |
| mixed, steer within class | 1.74x | 36.6 | 4.04 | 92.0 | 13.5% | 28.8 | 70/8/22 % |
