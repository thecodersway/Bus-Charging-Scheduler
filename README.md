# Bus Charging Scheduler

A Python + Streamlit application that schedules and coordinates electric bus fleets, charging station queues, and route constraints. The scheduler is designed with extensibility and scalability in mind, using a modular architecture that separates plan generation, event-driven simulation, and soft-rule scoring.

## 🚀 How to Run Locally

### 1. Prerequisites
Ensure you have Python 3.9+ installed on your system.

### 2. Set Up a Virtual Environment & Install Dependencies
Run the following commands in your terminal to clone and initialize the local environment:

```bash
# Navigate to the project directory
cd bus-charging-scheduler/

# Create a python virtual environment
python3 -m venv venv

# Activate the virtual environment
source venv/bin/activate

# Install the required dependencies
pip install -r requirements.txt
```

### 3. Launch the Streamlit Web Application
Once dependencies are installed, start the Streamlit server:

```bash
streamlit run app.py
```
This will automatically open the application in your default browser at `http://localhost:8501`.

---

## ⚙️ Customization & Extending the Scheduler

The framework is highly decoupled, making customization straightforward.

### 1. How to Change a Soft-Rule Weight
All optimization weights are defined directly in the scenario JSON configuration files (under `data/`). You can also tune them in real-time via the Streamlit sidebar sliders.

To change weights in the data file, modify the `weights` block in `data/scenarioX.json`:
```json
"weights": {
  "individual": 1.5,
  "operator": 1.0,
  "overall": 2.0
}
```

### 2. How to Add a New Soft-Rule / Optimization Objective
To add a new soft rule (e.g., a penalty for charging during peak hours with high electricity costs):

1. **Create a Scorer Class** in `scheduler/scoring.py` inheriting/following the structure of existing scorers:
   ```python
   class ElectricityCostScorer:
       def calculate(self, scenario: Scenario, timelines: dict[str, BusTimeline]) -> float:
           # Calculate and return penalty score based on charging time-of-day
           total_cost = 0.0
           for timeline in timelines.values():
               for event in timeline.events:
                   if event.event_type == "START_CHARGE":
                       # Apply penalty if event.time is during peak hours
                       if 17 <= event.time.hour <= 21:
                           total_cost += 50.0  # Peak penalty
           return total_cost
   ```

2. **Register the Scorer** in the `calculate_score` function of `scheduler/scoring.py`:
   ```python
   def calculate_score(scenario: Scenario, timelines: dict[str, BusTimeline]) -> dict:
       # Existing scorers...
       cost_scorer = ElectricityCostScorer()
       cost_penalty = cost_scorer.calculate(scenario, timelines)
       
       # Extract the weight (or use a default)
       w_cost = scenario.weights.get("electricity_cost", 1.0)
       
       # Update overall score
       weighted_score += w_cost * cost_penalty
   ```

### 3. How to Add a New Hard Rule / Constraint
To add a new physical hard constraint (e.g., driver shift duration limits):

1. **Create a Constraint Class** in `constraints/` inheriting from `BaseConstraint`:
   ```python
   # constraints/shift_constraint.py
   from constraints.base import BaseConstraint
   
   class ShiftConstraint(BaseConstraint):
       def validate(self, scenario: Scenario, bus_id: str, timeline: BusTimeline) -> bool:
           # Validate that the total travel + wait time doesn't exceed 8 hours (480 minutes)
           transit_time = (timeline.arrival_time - timeline.events[0].time).total_seconds() / 60.0
           return transit_time <= 480.0
   ```

2. **Hook the Constraint** into the validation check inside the planner or verify script to filter out invalid paths before evaluation.
