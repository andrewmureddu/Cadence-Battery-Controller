"""Demand signals.

synthetic_frequency()  grid frequency deviation (Hz) built from three
                       Ornstein-Uhlenbeck components plus occasional
                       generation-loss events. Statistically plausible for
                       a large synchronous grid; NOT measured data.
droop_response()       turns a frequency deviation into a power request,
                       with a deadband and linear droop to full power.
"""

import math
import random


def synthetic_frequency(seconds, dt=1.0, seed=0,
                        components=((900.0, 0.045), (60.0, 0.035), (4.0, 0.010)),
                        trips_per_day=2.0, trip_depth_hz=0.25, trip_recovery_s=60.0):
    rng = random.Random(seed)
    n = int(seconds / dt)
    states = [0.0] * len(components)
    coefs = []
    for tau, sigma in components:
        a = math.exp(-dt / tau)
        coefs.append((a, sigma * math.sqrt(1 - a * a)))
    p_trip = trips_per_day * dt / 86400.0
    trip = 0.0
    trip_decay = math.exp(-dt / trip_recovery_s)
    out = []
    for _ in range(n):
        for j, (a, s) in enumerate(coefs):
            states[j] = a * states[j] + s * rng.gauss(0.0, 1.0)
        if rng.random() < p_trip:
            trip -= trip_depth_hz
        trip *= trip_decay
        out.append(sum(states) + trip)
    return out


def droop_response(df_hz, p_rated_kw, deadband_hz=0.015, full_at_hz=0.2):
    """Power request (kW, + = deliver) for each frequency deviation."""
    span = full_at_hz - deadband_hz
    out = []
    for df in df_hz:
        x = abs(df)
        if x <= deadband_hz:
            out.append(0.0)
            continue
        frac = min(1.0, (x - deadband_hz) / span)
        out.append(-math.copysign(frac * p_rated_kw, df))
    return out
