# Cadence — the napkin-math version

**Status:** first-principles sketch, v1. It replaces the v0 battery disclosure (kept in
[`archive/v0-battery-sketch/`](../archive/v0-battery-sketch/)). Every number here can be
reproduced with `python3 sim/napkin_checks.py`. These are toy models, not domain
simulations.

---

## 1. The problem, stated without batteries

You have a **pool of units** that together must serve a **demand**. Using a unit wears it out.
The units may be of different kinds, and the kinds wear differently under different kinds of load.

The questions are:

- How should the demand be split across units at each moment?
- Which unit should play which role, and when should roles change?
- How do you get the pool to wear out *on a schedule you chose*, not by accident?

**Formal sketch**

| Symbol | Meaning |
|---|---|
| `P(t)` | demand that must be served (power, flow, writes/s, load…) |
| `u_i(t)` | share of the demand given to unit *i*; `Σ u_i = P` |
| `x_i` | internal state of unit *i* (charge, temperature, fill level, fatigue…) |
| `h_i ∈ [0,1]` | health; 1 = new, 0 = end of life |
| `dh_i/dt = −w_i(u_i, x_i)` | wear rate, which depends on the unit's type, load and state |
| `T_i` | target end-of-life time for unit *i* |

The controller has three loops running on three timescales:

| Loop | Timescale | Decides | v0 name |
|---|---|---|---|
| **Dispatch** | every tick | how much each unit carries right now | — |
| **Alignment** | seconds–hours | bring each unit's state `x_i` back to its healthy band | "alignment" |
| **Cadence** | days–months | which unit gets which role, to steer health `h_i(t)` toward its target `T_i` | "cadence / rotation" |

Each loop has one lever, and each lever has a condition under which it helps.

---

## 2. Lever 1: share or rotate? The curvature rule

Take `N` identical units and a load `P`. Model the wear of one *engaged* unit as

```
w(u) = w0 + a·u^k
```

- `w0` is the cost of being engaged at all (running hours, idle losses, a start event).
- `a·u^k` is wear that depends on load. If `k > 1`, wear is convex: doubling the load more than doubles the wear.

Spread `P` over `n` engaged units:

```
W(n) = n·w0 + a·P^k·n^(1−k)
```

- **Convex wear and no fixed cost** (`k>1`, `w0=0`): engage every unit. Sharing beats rotating by `N^(k−1)`.
- **Fixed cost and linear wear** (`k=1`, `w0>0`): engage one unit and rotate which one. Rotating beats sharing by `(N−1)·w0`.
- **Both** (the usual real case): there is an optimal number of engaged units,

```
n* = P · ((k−1)·a / w0)^(1/k)
```

  So `n*` scales **linearly with load**. Engage `n*` units and rotate *which* `n*` units over time
  to even out wear.

| case (N=8, P=4) | best n | n* | rotate (n=1) | share (n=8) |
|---|---|---|---|---|
| k=2, w0=0 | 8 | ∞ | 16.0 | 2.0 |
| k=1, w0=1 | 1 | — | 5.0 | 12.0 |
| k=2, w0=1 | 4 | 4.0 | 17.0 | 10.0 |
| k=2, w0=4 | 2 | 2.0 | 20.0 | 34.0 |

**What this means:** rotation is not automatically good. Under convex wear, which is how
most battery cycling behaves, rotating *concentrates* stress and makes things worse. Rotation pays
only when there is a fixed engagement cost or a recovery effect (Lever 3). The v0 claim that
"rotating roles reduces ΔSoC" only holds if rotation means *sharing*.

This one formula covers two practices that are usually treated separately: battery cells sharing
current in parallel, and lead/lag rotation in pump and chiller plants.

**Update from simulation** ([roles-and-cadence.md](roles-and-cadence.md)): there is a third
condition. Rotation also pays when a role is **indivisible**, meaning only a few units can hold it
at a time (the front of a paceline, the one unit on a converter). Where power is divisible,
sharing beat role rotation at every setting tested.

---

## 3. Lever 2: specialize by frequency band (bulk / sprinter)

This lever applies when the units are of *different kinds* and each kind has a comparative
advantage. Cheap-per-capacity units (bulk) wear badly from peaks and microcycles.
Expensive-per-capacity units (sprinter) take peaks and cycles almost for free.

Split the demand by timescale:

```
bulk:      P̄  = low-pass(P, τ)        (first-order filter, time constant τ)
sprinter:  P̃  = P − P̄
```

Two results come out of this.

**(a) Alignment comes for free, and the sprinter's size has a formula.**
For a first-order filter, `dP̄/dt = (P − P̄)/τ`, so the sprinter's stored energy is exactly

```
E_s(t) = τ · (P̄(t) − P̄(0))       ⇒      sprinter size ≈ τ · (max P̄ − min P̄)
```

The sprinter re-centers itself without any extra control law. Its size is set by
`τ` times the range of the *smoothed* demand. The script matches this formula to within a few
percent (columns "sprinter kWh" and "formula").

**(b) The demand itself caps how much the bulk can be relieved.**
Let `E+` be the energy delivered and `E−` the energy returned (regen, back-flow). Even with an
ideal sprinter, the bulk still has to carry the net energy. The best possible reduction in bulk
throughput is

```
S_max = (E+ + E−) / |E+ − E−|          (the demand's recirculation ratio)
```

Applied to the v0 drive traces:

| profile | S_max | bulk peak power (τ=60 s) | bulk I²R heat (τ=60 s) | sprinter needed |
|---|---|---|---|---|
| synthetic stop-go | 1.9× | 36 → 12.5 kW | 5.2× lower | ~0.15 kWh |
| v0 urban, 45 min | 2.1× | 47 → 10.8 kW | 6.9× lower | ~0.11 kWh |
| v0 mountain, 60 min | 3.9× | 43 → 32 kW (→12 kW at τ=600 s) | 1.5× (11.7× at τ=600 s) | 0.9–1.8 kWh |

**What this means:**

- The ×20–×40 "ΔSoC suppression" in v0 cannot come from this lever on driving. Driving
  recirculates only 2–4× its net energy.
- What the bulk **does** gain is a **3–4× lower peak power and 5–12× less resistive heating**.
  This also protects LFP from cold regen, where lithium plating limits how fast it can charge. So
  the real win is in power and heat, not cycle depth.
- The sprinter can be **very small**: about 0.1–0.2 kWh for urban stop-go and about 2 kWh for long
  grades. That is far less than the 5 LTO modules in v0, which changes the cost picture
  completely.
- The lever is strongest where demand is close to **zero-mean**, so that `S_max → ∞`: grid
  frequency regulation, cranes, elevators, port and mine equipment with heavy regen, and
  write-heavy caches that get overwritten.

---

## 4. Lever 3: steer health (the cadence loop)

Even units of the same kind are not identical. Manufacturing spread and position (one module runs
hotter) make them wear at different rates. Fixed roles let that spread grow. Plain rotation keeps
the spread from the roles, but the hidden spread between units remains.

**Steering rule:** each epoch, give the hard roles to the units with the highest *required wear rate*

```
priority_i = h_i / (T_i − t)
```

- If every target `T_i` is the same, the units **synchronize**: they all wear out together, so you
  pay one replacement event instead of N.
- If the targets `T_i` are spread out, the units **stagger**: they wear out one after another on
  schedule. That keeps availability up and avoids correlated failure. (Drives bought in one batch
  that fail together in RAID are the classic example.)

It is the same rule in both cases. Only the target schedule changes. Synchronizing is just one
choice.

Toy result: 6 units, 2 hard slots, ±15% hidden spread in wear rate.

| policy | first EOL | last EOL | spread |
|---|---|---|---|
| fixed assignment | 351 | 768 | 417 |
| round robin | 572 | 655 | 83 |
| steer → synchronize | 630 | 631 | **1** |
| steer → stagger (targets 420…780) | 419 | 721 | 302 (deliberate) |

**Steering across different kinds of unit.** Bulk and sprinter units can't swap roles. The cadence
loop can still move wear *between* the two classes slowly, by adjusting the band boundary `τ`.
Raising `τ` moves wear onto the sprinter; lowering it moves wear onto the bulk. This gives a
concrete meaning to v0's "synchronized aging across heterogeneous technologies": the slow loop
tunes `τ` so that both classes' health curves land on their targets.

**When rotation helps in its own right:** when a unit's state recovers during rest, and that
state drives wear. Examples are temperature, the stored charge level, muscle fatigue, and an SSD's
SLC cache. A unit should be in the hard role for a fraction of the time set by
`(stress time constant) / (stress + recovery time constants)`. This is the part of the v0 idea
that is genuinely about *cadence*, and it is not modeled yet.

---

## 5. Where the same structure shows up

| Domain | Bulk | Sprinter | Alignment (state restore) | Cadence goal |
|---|---|---|---|---|
| EV / bus storage | LFP | LTO, ultracap | re-center sprinter charge; pre-cool | sync replacement; protect against cold regen |
| Grid frequency regulation | battery | flywheel / ultracap | re-center charge level | demand is near zero-mean, so huge `S_max` |
| SSD / storage tiers | TLC/QLC | SLC cache | flush cache when idle | wear leveling; stagger drives in an array |
| Pump / chiller / compressor plants | base units | small jockey unit or VFD | — | `n*` staging + equal running hours |
| Compute | efficiency cores | performance cores | cool down between bursts | spread thermal aging (electromigration) |
| Fleets (vehicles, aircraft) | long steady routes | short high-cycle routes | maintenance windows | balance cycles vs hours |
| Biology (inspiration) | slow-twitch fibers | fast-twitch fibers | rest and recovery | Henneman's size principle |
| Teams | steady roles | on-call / surge | rest between shifts | rotation to prevent burnout |

**Honest prior-art note.** Each lever already exists *within* its own domain: battery/ultracap
power splitting by filter, wear leveling, lead/lag pump rotation, the size principle, thermal-aware
scheduling. What may be new is the **combined, domain-independent formulation**:

- the curvature rule and `n*` (Lever 1)
- band splitting with its two closed-form results (Lever 2)
- health steering toward a chosen end-of-life schedule, across unit kinds, via the band boundary
  (Lever 3)

Under CC0, publishing that combination clearly and precisely is what makes it useful prior art.

---

## 6. What the napkin math kills, keeps and adds (vs v0)

| v0 claim | Verdict |
|---|---|
| ×20–×40 ΔSoC suppression on bulk | **Killed** for driving (capped at about 2–4×). Possible only for near zero-mean demand. |
| Rotating roles reduces wear | **Conditional**: only with a fixed engagement cost or recovery effects. |
| Sprinters absorb spikes and regen | **Kept and sharpened**: 3–4× lower bulk peak, 5–12× less heating, from a tiny sprinter. |
| Synchronized aging | **Generalized** into health-trajectory steering (synchronize *or* stagger). |
| Flat 12-year cost of ownership | **Unsupported**. Needs aging as a model output, plus calendar aging. |
| "2–2–3 cadence" | **Undefined in v0**. Should be an *output* of Lever 1 + Lever 3, not a fixed input. |

---

## 7. Open questions and next steps

1. ~~What did "2–2–3" mean?~~ Answered: three roles (anchor, mediators, sprinters) rotated through
   the units. Simulated in [roles-and-cadence.md](roles-and-cadence.md).
2. **Domain-agnostic core.** A small library where each domain supplies its unit models (`w_i`,
   state dynamics, limits) and the core supplies dispatch, alignment and cadence.
3. **Recovery dynamics.** Add state that recovers during rest, so Lever 3's own benefit can be
   measured.
4. **First real domain test.** Pick the case with the largest `S_max` and the cleanest public
   data. Grid frequency regulation is the strongest candidate.
5. **Fair baselines everywhere**: the same budget with one unit kind, and the conventional
   controller for that domain without the cadence loop.
