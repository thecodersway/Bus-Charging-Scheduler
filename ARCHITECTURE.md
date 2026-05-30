# Architecture Design Document: Bus Charging Scheduler

## 🏛️ System Architecture

The Bus Charging Scheduler is structured into four highly decoupled, independent layers. This separation of concerns ensures that the logic for simulation, physical constraints, optimization, and presentation can evolve independently.

```
                  ┌───────────────────────┐
                  │  Scenario Config JSON │
                  └───────────┬───────────┘
                              │ load_scenario()
                              ▼
                  ┌───────────────────────┐
                  │    Models (Domain)    │
                  └───────────┬───────────┘
                              │
            ┌─────────────────┼─────────────────┐
            ▼                 ▼                 ▼
   ┌─────────────────┐ ┌───────────────┐ ┌───────────────┐
   │ Path Generator  │ │  Simulator    │ │Scoring Engine │
   │  (DFS Router)   │ │(Event-Driven) │ │(Soft Rules)   │
   └────────┬────────┘ └───────┬───────┘ └───────┬───────┘
            │                  │                 │
            └─────────────────►├◄────────────────┘
                               │
                               ▼
                   ┌───────────────────────┐
                   │  Greedy Coordinator  │
                   └───────────┬───────────┘
                               │
                               ▼
                   ┌───────────────────────┐
                   │     Streamlit UI      │
                   └───────────────────────┘
```

### 1. Data Model (Domain Layer)
Defines basic abstractions (`Bus`, `Station`, `Route`, `Scenario`) using Python `@dataclass`. All configurations, topology, and inputs are dynamic, loaded from a JSON scenario file.

### 2. Event-Driven Simulator (Simulation Layer)
Runs a chronological discrete event loop. It maintains a priority queue of events (`DEPART`, `ARRIVE`, `START_CHARGE`, `END_CHARGE`, `ARRIVE_DEST`) and state trackers for charger availability and queues at each station. 

### 3. Scoring Engine (Soft Rules Layer)
An extensible module containing decoupled calculators for soft penalties (individual wait, operator fleet variance, and overall transit time). It calculates a single unified penalty score using weights read from the scenario.

### 4. Sequential Greedy Planner (Optimization Layer)
Coordinates the assignments. It orders buses by departure time and schedules them one by one. For each bus, it generates all valid paths, simulates them in combination with already committed buses, and picks the path that yields the lowest incremental score.

---

## ⚖️ Tradeoffs & Optimization Choice

### Sequential Greedy Strategy
We implemented a **Sequential Greedy Planner** where buses are routed in order of departure. 

* **Why it works**: It is 100% deterministic, has zero hyperparameters (no cooling rates or random seeds), and executes in milliseconds (evaluating 20 buses over 8 paths requires only 160 fast simulation runs).
* **Limitation (Local Optimum)**: Because decisions are made sequentially, earlier departures (e.g. Bus 1) are scheduled without considering how they might block later departures (e.g. Bus 20). 
* **Design Defensibility**: The architecture **intentionally separates plan generation, simulation, and scoring**. The greedy planner acts as a pluggable component. If the fleet size grows and global coordination is required, the sequential greedy algorithm can be replaced with a global solver (e.g., Integer Linear Programming, Simulated Annealing, or Beam Search) **without changing the simulator, scoring engine, or data model**.

---

## 🛠️ Data-Driven Extensibility

The scenario data structure was designed to handle common operational changes entirely through configuration data (no code changes):

* **Add a new station / depot**: Simply insert a node dict with an `id` and a `type` (`"depot"` or `"charging_station"`) into the JSON's `route.nodes` array and update segment distances. The DFS path generator and simulator automatically adapt.
* **Change segment distances**: Update the `route.distances` array. Travel time and battery range consumption will adjust automatically.
* **Modify charger capacity**: Adjust the `chargers` property of a station in the `route.nodes` list (e.g. double chargers from `1` to `2`).
* **Modify battery range, charging speed, or bus speed**: Adjust `battery_range_km`, `charging_duration_min`, or `bus_speed_kmh` in the `config` block of the JSON.
* **Add a new operator**: Insert buses with a new operator name in the JSON's `buses` list. The `OperatorFleetScorer` automatically groups and evaluates variance for the new fleet dynamically.

---

## 📝 Assumptions Made

1. **Travel Speed & Time**: Buses travel at a constant, uniform speed (default 60 km/h) with no traffic fluctuations. Since 60 km/h is exactly 1 km per minute, travel time in minutes is equal to travel distance in km.
2. **Battery Consumption**: Battery range is consumed linearly with distance driven. Waiting in a queue at a charging station is stationary and consumes no energy.
3. **Charging**: Charging stations always charge the battery to full (resetting range to 240 km) and take exactly 25 minutes, regardless of the initial SoC upon arrival.
4. **Queue Resolution**: Station queues are resolved strictly First-Come-First-Served (FCFS). Ties (multiple buses arriving at the exact same millisecond) are broken deterministically using the alphabetical order of their Bus IDs.
5. **Depots**: The origin and destination depots (Bengaluru and Kochi) have slow chargers with infinite capacity. Buses are assumed to depart with a full charge, and no queueing occurs at the final destination.
