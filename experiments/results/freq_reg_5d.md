# Frequency regulation: 5 days, seed 1, rotation every 2 h

Signal is SYNTHETIC (see cadence/signals.py), not measured grid data.

- Demand: 2190 kWh/day delivered, 2060 kWh/day absorbed
- Units each role needs (anchor / mediator / sprinter): 17.3 / 6.0 / 7.3 = 30.6 units, pool has 15 -> does NOT fit; counts used: 8-3-4

## A. Policies (hard roles)

Projected years to end of life (mean / first unit / spread across units):

| policy | k=1.0: mean / first / spread | k=1.3: mean / first / spread | k=2.0: mean / first / spread |
|---|---|---|---|
| share | 5.0 / 4.5 / 19% | 7.7 / 6.9 / 19% | 12.2 / 11.0 / 19% |
| share, steered | 5.0 / 4.7 / 10% | 7.7 / 7.2 / 9% | 12.2 / 11.5 / 9% |
| fixed 8-3-4 | 3.4 / 1.5 / 99% | 6.1 / 2.6 / 164% | 9.4 / 5.4 / 149% |
| ring 8-3-4 | 3.0 / 2.7 / 21% | 4.8 / 4.3 / 25% | 7.7 / 6.8 / 31% |
| steer 8-3-4 | 3.0 / 2.8 / 14% | 4.7 / 4.7 / 1% | 7.6 / 7.0 / 12% |
| ring 4-4-7 (~2:2:3) | 3.2 / 2.9 / 20% | 4.9 / 4.5 / 22% | 7.4 / 6.6 / 24% |

| policy | unit throughput / demand | internal circulation % | losses % of demand | unserved kWh | steps reallocated | max temp C | wear split cycle/C-rate/cal (k=1.3) |
|---|---|---|---|---|---|---|---|
| share | 1.02x | 0.0 | 2.61 | 0.0 | 0.0% | 25.8 | 61/2/37 % |
| share, steered | 1.02x | 0.0 | 2.61 | 0.0 | 0.0% | 25.9 | 61/2/38 % |
| fixed 8-3-4 | 1.78x | 37.9 | 4.08 | 0.1 | 3.6% | 28.4 | 68/8/24 % |
| ring 8-3-4 | 1.76x | 37.3 | 4.08 | 0.0 | 10.1% | 28.9 | 68/8/24 % |
| steer 8-3-4 | 1.78x | 37.9 | 4.10 | 0.0 | 9.6% | 28.6 | 69/7/24 % |
| ring 4-4-7 (~2:2:3) | 1.63x | 30.9 | 3.91 | 0.0 | 26.8% | 31.8 | 67/8/25 % |

## B. From sharing (soft = 0) to hard roles (soft = 1), ring rotation

| policy | k=1.0: mean / first / spread | k=1.3: mean / first / spread | k=2.0: mean / first / spread |
|---|---|---|---|
| ring, soft = 0 | 5.0 / 4.5 / 19% | 7.7 / 6.9 / 19% | 12.2 / 11.0 / 19% |
| ring, soft = 0.1 | 5.0 / 4.5 / 20% | 7.6 / 6.8 / 21% | 12.0 / 10.8 / 24% |
| ring, soft = 0.25 | 4.7 / 4.3 / 21% | 7.2 / 6.5 / 24% | 11.4 / 10.1 / 28% |
| ring, soft = 0.5 | 4.1 / 3.7 / 21% | 6.5 / 5.8 / 25% | 10.2 / 9.0 / 31% |
| ring, soft = 1 | 3.0 / 2.7 / 21% | 4.8 / 4.3 / 25% | 7.7 / 6.8 / 31% |

| policy | unit throughput / demand | internal circulation % | losses % of demand | unserved kWh | steps reallocated | max temp C | wear split cycle/C-rate/cal (k=1.3) |
|---|---|---|---|---|---|---|---|
| ring, soft = 0 | 1.02x | 0.0 | 2.61 | 0.0 | 0.0% | 25.8 | 61/2/37 % |
| ring, soft = 0.1 | 1.03x | 0.8 | 2.63 | 0.0 | 0.3% | 25.9 | 61/2/37 % |
| ring, soft = 0.25 | 1.10x | 4.0 | 2.74 | 0.0 | 1.9% | 26.4 | 62/2/36 % |
| ring, soft = 0.5 | 1.27x | 12.8 | 3.06 | 0.0 | 5.5% | 27.1 | 65/3/32 % |
| ring, soft = 1 | 1.76x | 37.3 | 4.08 | 0.0 | 10.1% | 28.9 | 68/8/24 % |
