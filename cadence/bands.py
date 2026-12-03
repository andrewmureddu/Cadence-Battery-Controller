"""Three-band split of a demand signal.

    slow  = LP(P, tau_slow)              -> anchors
    mid   = LP(P, tau_fast) - slow       -> mediators
    fast  = P - LP(P, tau_fast)          -> sprinters

The three bands always sum to P. Each first-order residual band integrates
to tau * (change of the filter output), so the energy a band moves is bounded
and self-centering (see docs/napkin.md, Lever 2).
"""


class ThreeBandSplitter:
    def __init__(self, tau_fast, tau_slow, dt, initial=0.0):
        if not 0 < tau_fast < tau_slow:
            raise ValueError("need 0 < tau_fast < tau_slow")
        self.a_fast = dt / (tau_fast + dt)
        self.a_slow = dt / (tau_slow + dt)
        self.lp_fast = initial
        self.lp_slow = initial

    def step(self, p):
        self.lp_fast += self.a_fast * (p - self.lp_fast)
        self.lp_slow += self.a_slow * (p - self.lp_slow)
        slow = self.lp_slow
        mid = self.lp_fast - self.lp_slow
        fast = p - self.lp_fast
        return slow, mid, fast
