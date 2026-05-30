from models.scenario import Scenario
from models.bus import Bus
from scheduler.planner import generate_valid_paths
from scheduler.simulator import simulate, ChargingPlan, BusTimeline
from scheduler.scoring import calculate_score

def optimize_schedule(scenario: Scenario) -> tuple[dict[str, ChargingPlan], dict[str, BusTimeline], dict]:
    """
    Schedules buses sequentially in order of departure.
    For each bus, tries all valid charging paths and chooses the path 
    that minimizes the overall weighted score.
    
    Returns:
        tuple containing:
        - dict[bus_id -> ChargingPlan] (the chosen plan for each bus)
        - dict[bus_id -> BusTimeline] (the final simulation timelines)
        - dict (the final score metrics)
    """
    # Sort buses by departure time, breaking ties deterministically by bus ID
    sorted_buses = sorted(scenario.buses, key=lambda b: (b.departure_time, b.id))
    
    plans = {}
    scheduled_buses = []
    
    for bus in sorted_buses:
        # Generate valid charging path options for the current bus
        candidate_paths = generate_valid_paths(scenario, bus)
        if not candidate_paths:
            raise ValueError(
                f"No valid charging path found for bus '{bus.id}'. "
                f"It is physically impossible to complete the journey within the battery range limits."
            )
            
        best_path = None
        best_score = float('inf')
        
        # Test each path in combination with already scheduled buses
        test_buses = scheduled_buses + [bus]
        for path in candidate_paths:
            plans[bus.id] = ChargingPlan(bus_id=bus.id, charging_stations=path)
            
            # Simulate only the subset of buses scheduled up to this point
            temp_scenario = Scenario(
                name=scenario.name,
                config=scenario.config,
                weights=scenario.weights,
                route=scenario.route,
                buses=test_buses
            )
            
            timelines = simulate(temp_scenario, plans)
            scores = calculate_score(temp_scenario, timelines)
            total_score = scores["total"]
            
            if total_score < best_score:
                best_score = total_score
                best_path = path
                
        # Commit the best path for this bus
        plans[bus.id] = ChargingPlan(bus_id=bus.id, charging_stations=best_path)
        scheduled_buses.append(bus)
        
    # Generate final simulation traces and scores with all buses scheduled
    final_timelines = simulate(scenario, plans)
    final_scores = calculate_score(scenario, final_timelines)
    
    return plans, final_timelines, final_scores
