"""Fleet-level cadence: indivisible units (vehicles, machines, people)
take one job each per day. Jobs differ in how hard they are.

This is the setting where a role cannot be shared: a vehicle either drives
the hard route today or it does not. Rotation and steering are the only
ways to even out, or deliberately shape, how the fleet wears.

Domain-agnostic. The domain supplies:
    damage(job, soh)   life used per day (fraction of a life, unit multiplier 1)
    feasible(job, soh) can a unit at this state of health do this job?
    jobs               the job slots that must be filled every day
                       (hardest first is computed from damage at soh = 1)
"rest" is the job of a unit with nothing to do (calendar aging only).

Health: life used D (0 new, 1 end of life); soh = 1 - 0.2 * D
(end of life at 80% capacity, the usual battery convention).

Policies
    fixed          each unit has a home slot forever
    ring           home slots rotate around the fleet by one every day
    steer_sync     every day, hardest jobs go to the units with the most
                   life left -> all units age together
    steer_stagger  every day, hardest jobs go to the units with the highest
                   required wear rate (1 - D) / (T - t) toward their own
                   target retirement day T = installed + f * L; the initial
                   fleet's f is spread out (or the fleet starts at mixed
                   ages) so units retire one after another; L adapts to
                   the pack lives actually observed
All policies use the same dispatcher fallback: a unit that cannot do its
job (or is in the shop) is swapped for the healthiest available unit that
can; a slot nobody can fill is a failed job.

Shop: units that reach end of life are out of service until replaced; the
shop replaces at most `shop_per_day` units per day (the unit is out that
day too).
"""

import random

RETIRE_D = 1.0


def soh_of(d):
    return 1.0 - 0.2 * min(d, 1.5)


class Fleet:
    def __init__(self, n_units, jobs, damage, feasible, policy="ring", seed=0,
                 mult_spread=0.15, shop_per_day=1, nominal_life_days=None,
                 stagger=(0.6, 1.4), mixed_age=False, adapt_life=True):
        if policy not in ("fixed", "ring", "steer_sync", "steer_stagger"):
            raise ValueError(policy)
        self.n, self.policy = n_units, policy
        self.damage, self.feasible = damage, feasible
        # slots: hardest first, padded with "rest" up to the number of units
        self.jobs = sorted(jobs, key=lambda j: damage(j, 1.0), reverse=True)
        if len(self.jobs) > n_units:
            raise ValueError("more daily jobs than units")
        self.slots = self.jobs + ["rest"] * (n_units - len(self.jobs))
        self.rng = random.Random(seed)
        self.spread = mult_spread
        self.D = [0.0] * n_units
        self.mult = [self._new_mult() for _ in range(n_units)]
        self.installed = [0] * n_units
        self.shop_per_day = shop_per_day
        self.waiting = []                 # unit ids due for replacement, FIFO
        mean_rate = sum(damage(j, 0.95) for j in self.slots) / n_units
        self.L = float(nominal_life_days or int(1.0 / mean_rate))
        self.adapt = adapt_life
        self._lives = []
        lo, hi = stagger
        order = list(range(n_units))
        self.rng.shuffle(order)
        # each unit's target retirement day is installed + f * L, with L the
        # (adaptively estimated) pack life; f spreads the initial fleet out
        self.f = [1.0] * n_units
        if mixed_age:
            # a fleet already in service: packs spread evenly through their life
            for rank, i in enumerate(order):
                self.D[i] = 0.95 * (rank + 0.5) / n_units
                self.installed[i] = -int(self.D[i] * self.L)
        else:
            for rank, i in enumerate(order):
                self.f[i] = lo + (hi - lo) * rank / max(n_units - 1, 1)
        self._d_hist = []
        # results
        self.replacements = []            # (day, unit, life_days)
        self.failed_jobs = 0
        self.job_days = {j: [0] * n_units for j in set(self.slots)}

    def target(self, i):
        return self.installed[i] + self.f[i] * self.L

    def _update_life(self, day):
        if not self.adapt:
            return
        if self._lives:
            self.L = 0.7 * self.L + 0.3 * self._lives[-1]
        elif day >= 365 and day % 30 == 0:
            # no retirements yet: life implied by the fleet's recent wear rate
            old = self._d_hist[-365]
            rate = sum(a - b for a, b in zip(self.D, old)) / (365.0 * self.n)
            if rate > 0:
                self.L = 1.0 / rate

    def _new_mult(self):
        return 1.0 + self.rng.uniform(-self.spread, self.spread)

    # ---- assignment ---------------------------------------------------
    def _assign(self, day, avail):
        """Return {unit: job} for today's available units."""
        out = {}
        if self.policy in ("fixed", "ring"):
            shift = day if self.policy == "ring" else 0
            for i in avail:
                job = self.slots[(i + shift) % self.n]
                if job != "rest" and self.feasible(job, soh_of(self.D[i])):
                    out[i] = job
        else:
            if self.policy == "steer_sync":
                prio = {i: 1.0 - self.D[i] for i in avail}
            else:
                prio = {i: (1.0 - self.D[i]) / max(self.target(i) - day, 1.0) for i in avail}
            free = sorted(avail, key=lambda i: prio[i], reverse=True)
            for job in self.jobs:                       # hardest first
                for i in free:
                    if self.feasible(job, soh_of(self.D[i])):
                        out[i] = job
                        free.remove(i)
                        break
        # dispatcher fallback: fill any open job (hardest first) with the
        # healthiest available unit that has no job and can do it
        filled = {}
        for j in out.values():
            filled[j] = filled.get(j, 0) + 1
        need = {}
        for j in self.jobs:
            need[j] = need.get(j, 0) + 1
        for job in self.jobs:
            if filled.get(job, 0) >= need[job]:
                continue
            spare = sorted((i for i in avail if i not in out), key=lambda i: self.D[i])
            for i in spare:
                if self.feasible(job, soh_of(self.D[i])):
                    out[i] = job
                    filled[job] = filled.get(job, 0) + 1
                    break
            else:
                pass
        return out

    # ---- one day ------------------------------------------------------
    def step(self, day):
        # shop
        in_shop = []
        for _ in range(self.shop_per_day):
            if self.waiting:
                i = self.waiting.pop(0)
                life = day - self.installed[i]
                self.replacements.append((day, i, life))
                if self.installed[i] >= 0:          # only lives observed from new
                    self._lives.append(life)
                    if self.adapt and len(self._lives) == 1:
                        self.L = float(life)
                    else:
                        self._update_life(day)
                self.D[i], self.mult[i], self.installed[i] = 0.0, self._new_mult(), day
                self.f[i] = 1.0
                in_shop.append(i)
        avail = [i for i in range(self.n) if i not in in_shop and i not in self.waiting]
        out = self._assign(day, avail)
        n_done = len(out)
        self.failed_jobs += len(self.jobs) - n_done
        for i in range(self.n):
            job = out.get(i, "rest")
            self.job_days[job][i] += 1
            self.D[i] += self.mult[i] * self.damage(job, soh_of(self.D[i]))
            if self.D[i] >= RETIRE_D and i not in self.waiting:
                self.waiting.append(i)

    def run(self, days):
        for d in range(days):
            self._d_hist.append(list(self.D))
            if len(self._d_hist) > 366:
                self._d_hist.pop(0)
            if not self._lives:
                self._update_life(d)
            self.step(d)
        return self

    # ---- summary ------------------------------------------------------
    def summary(self, days, pack_cost, labor, fail_cost, window=30):
        n_rep = len(self.replacements)
        residual = sum(pack_cost * max(0.0, 1.0 - d) for d in self.D)
        # biggest replacement wave: most replacements inside any `window` days
        rep_days = sorted(d for d, _, _ in self.replacements)
        wave = 0
        j = 0
        for k, d in enumerate(rep_days):
            while rep_days[j] < d - window + 1:
                j += 1
            wave = max(wave, k - j + 1)
        lives = [life for _, _, life in self.replacements]
        cost = n_rep * (pack_cost + labor) + self.failed_jobs * fail_cost
        # the initial fleet is bought before day 0 in every policy; credit
        # the life left in the packs installed at the end of the horizon
        years = days / 365.0
        return {
            "replacements": n_rep,
            "failed_jobs": self.failed_jobs,
            "wave": wave,
            "first_replacement_yr": (rep_days[0] / 365.0) if rep_days else None,
            "mean_life_yr": (sum(lives) / len(lives) / 365.0) if lives else None,
            "cost_per_year": (cost - residual) / years,
            "life_used_per_year": (n_rep + sum(min(d, 1.0) for d in self.D)) / years,
        }
