"""Cadence: wear-aware orchestration of a pool of units serving a shared demand.

Three roles, rotated through the pool by the cadence:

- anchor:    carries the slow band of the demand (the steady energy)
- mediator:  carries the middle band, and absorbs the alignment flows that
             bring sprinters back to their target state
- sprinter:  carries the fast band (peaks, reversals)

The core (bands, policies, sim) is domain-agnostic. A domain supplies a unit
model (state, limits, losses, wear) and a demand signal. `units.BatteryUnit`
is the first unit model.
"""

ROLES = ("anchor", "mediator", "sprinter")
