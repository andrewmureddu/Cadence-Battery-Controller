# Cadence

**Wear-aware orchestration of heterogeneous unit pools.**

A pool of units serves a shared demand, and using a unit wears it out. Cadence is a control
framework for deciding:

- how to split the demand across units moment to moment (**dispatch**)
- how to keep each unit's internal state in its healthy band (**alignment**)
- which unit plays which role over time, so the pool wears out on a schedule you chose
  (**cadence**)

The project began as a battery controller (LFP bulk + LTO sprinters). It is being rebuilt from
first principles so that the same core applies to energy storage, storage tiers, pump plants,
compute, fleets and more.

## Start here

- [`docs/napkin.md`](docs/napkin.md): the first-principles version. It covers three levers, the
  conditions under which each one helps, closed-form results, and an honest comparison against
  the v0 claims.
- [`sim/napkin_checks.py`](sim/napkin_checks.py): reproduces every number in the napkin doc.
  Pure Python, no dependencies.

  ```
  python3 sim/napkin_checks.py
  ```

- [`docs/roles-and-cadence.md`](docs/roles-and-cadence.md): first per-unit simulations of the
  anchor / mediator / sprinter rotation on grid frequency regulation, covering what wins, what
  loses and why.
- [`docs/three-bus-vehicle.md`](docs/three-bus-vehicle.md): the three-bus architecture on vehicle
  duty, with LTO doing its real job (spikes and braking) and LFP's cold charge limits modelled.
- [`docs/heated-mediators.md`](docs/heated-mediators.md): heating a small rotating mediator group
  in the cold, with braking overflow put into the heaters and resting modules pre-warmed.
- [`docs/fleet-rotation.md`](docs/fleet-rotation.md): vehicles (indivisible units) taking turns on
  hard routes over 20 years, comparing synchronized and staggered retirements. Ends with a summary
  across all experiments.
- [`cadence/`](cadence/): the core package (band splitter, dispatch policies, simulation loop,
  battery unit model). Pure Python, no dependencies.
- [`experiments/`](experiments/): runnable experiments. Each one lists the predictions made before
  it was first run. Results are in `experiments/results/`.
- [`archive/v0-battery-sketch/`](archive/v0-battery-sketch/): the original battery disclosure,
  appendix, figures and stress-test CSVs, kept as they were.

## Status

This is an early sketch. The results come from toy models and are meant to show which ideas hold
up and why, not to predict real-world performance.

## License

[CC0 1.0 Universal](LICENSE.md). Released as open prior art: free for anyone to study, use or
adapt without restriction.

## Citation

> Mureddu, A. (2025). *Cadence Battery Controller (Embodiment of the Cadence Control Law).*
> GitHub repository. DOI: https://doi.org/10.5281/zenodo.17169371

That DOI refers to the v0 battery version.
