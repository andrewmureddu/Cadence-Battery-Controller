"""Simulation loop: serve a demand with a pool of units under a policy."""


def enforce_limits(u, units, dt):
    """Clip each unit to its limits and hand any shortfall to units with
    headroom (any role). Returns (u, unserved_kW)."""
    lims = [x.limits(dt) for x in units]
    out = list(u)
    short = 0.0
    for i, v in enumerate(out):
        dis, chg = lims[i]
        if v > dis:
            short += v - dis
            out[i] = dis
        elif v < -chg:
            short += v + chg
            out[i] = -chg
    for _ in range(2):
        if abs(short) < 1e-9:
            break
        if short > 0:
            room = [max(0.0, lims[i][0] - out[i]) for i in range(len(out))]
        else:
            room = [max(0.0, out[i] + lims[i][1]) for i in range(len(out))]
        total = sum(room)
        if total <= 0:
            break
        take = min(abs(short), total)
        sign = 1.0 if short > 0 else -1.0
        for i in range(len(out)):
            out[i] += sign * take * room[i] / total
        short -= sign * take
    return out, short


def _clip(u, units, dt):
    """Clip each unit to its limits without reallocation."""
    out, short = [], 0.0
    for x, v in zip(units, u):
        dis, chg = x.limits(dt)
        c = min(dis, max(-chg, v))
        short += v - c
        out.append(c)
    return out, short


def run(units, policy, demand_kw, dt, k_pool_per_h=0.5, soc_target=0.5, phase=None):
    """Serve the demand. Policies may define:
      realloc (bool)        False: shortfall is NOT handed to other units
                            (units on different buses can't help each other)
      on_converter(i)       False: unit i is on the direct DC bus, no converter loss
      extra_load(t, dt)     kW of auxiliary load (e.g. heaters) drawn from the
                            pool this step, added to the demand
      dump_overflow(kw, t, dt)
                            offered charge power no unit could absorb; returns
                            the kW the policy soaks up another way (e.g. heaters)
    phase: optional zero-argument callable naming the current phase (e.g.
    "drive", "depot"); unserved charge energy is also reported per phase.
    """
    return _run(units, policy, demand_kw, dt, k_pool_per_h, soc_target, phase)


def _run(units, policy, demand_kw, dt, k_pool_per_h, soc_target, phase=None):
    """demand_kw: iterable of requested power (kW, + = deliver).

    A slow pool-level SoC correction (allowed baseline adjustment in most
    frequency services) is added on top of the demand for every policy.
    """
    e_total = sum(x.capacity for x in units)
    unserved_kwh = 0.0
    unserved_dis_kwh = 0.0     # demand not delivered (derate)
    unserved_chg_kwh = 0.0     # energy offered but not absorbed (e.g. braking -> friction)
    chg_by_phase = {}
    circulation_kwh = 0.0
    realloc = getattr(policy, "realloc", True)
    conv_of = getattr(policy, "on_converter", None)
    extra_of = getattr(policy, "extra_load", None)
    dump_of = getattr(policy, "dump_overflow", None)
    aux_kwh = 0.0
    dumped_kwh = 0.0
    realloc_steps = 0
    t = 0.0
    n = 0
    for p in demand_kw:
        mean_soc = sum(x.soc * x.capacity for x in units) / e_total
        p_req = p + k_pool_per_h * e_total * (mean_soc - soc_target)
        if extra_of is not None:
            aux = extra_of(t, dt)
            aux_kwh += aux * dt / 3600.0
            p_req += aux
        u = policy.dispatch(t, p_req)
        u2, short = enforce_limits(u, units, dt) if realloc else _clip(u, units, dt)
        if short < 0 and dump_of is not None:
            took = dump_of(-short, t, dt)
            dumped_kwh += took * dt / 3600.0
            short += took
        if any(abs(a - b) > 1e-6 for a, b in zip(u, u2)):
            realloc_steps += 1
        unserved_kwh += abs(short) * dt / 3600.0
        if short > 0:
            unserved_dis_kwh += short * dt / 3600.0
        else:
            unserved_chg_kwh += -short * dt / 3600.0
            if phase is not None:
                k = phase()
                chg_by_phase[k] = chg_by_phase.get(k, 0.0) - short * dt / 3600.0
        # energy moved between units inside the pool (one unit charging
        # while another discharges): sum|u| - |sum u|, halved
        circulation_kwh += 0.5 * (sum(abs(v) for v in u2) - abs(sum(u2))) * dt / 3600.0
        if conv_of is None:
            for x, v in zip(units, u2):
                x.step(v, dt)
        else:
            for i, (x, v) in enumerate(zip(units, u2)):
                x.step(v, dt, conv=conv_of(i))
        t += dt
        n += 1
    return {
        "seconds": t,
        "steps": n,
        "unserved_kwh": unserved_kwh,
        "unserved_dis_kwh": unserved_dis_kwh,
        "unserved_chg_kwh": unserved_chg_kwh,
        "unserved_chg_by_phase": chg_by_phase,
        "circulation_kwh": circulation_kwh,
        "aux_kwh": aux_kwh,
        "dumped_kwh": dumped_kwh,
        "realloc_frac": realloc_steps / max(n, 1),
    }
