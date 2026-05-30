from models.scenario import Scenario
from scheduler.simulator import BusTimeline

def mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)

def variance(values: list[float]) -> float:
    if not values or len(values) < 2:
        return 0.0
    m = mean(values)
    return sum((v - m) ** 2 for v in values) / len(values)

def std_dev(values: list[float]) -> float:
    return variance(values) ** 0.5

class IndividualWaitScorer:
    """Penalizes long individual wait times using the sum of squared wait times."""
    def calculate(self, scenario: Scenario, timelines: dict[str, BusTimeline]) -> float:
        return sum(timeline.total_wait_min ** 2 for timeline in timelines.values())

class OperatorFleetScorer:
    """Measures fleet smoothness by calculating the standard deviation of transit times for each operator."""
    def calculate(self, scenario: Scenario, timelines: dict[str, BusTimeline]) -> float:
        operator_transit_times = {}
        for bus in scenario.buses:
            timeline = timelines[bus.id]
            transit_time = (timeline.arrival_time - bus.departure_time).total_seconds() / 60.0
            operator_transit_times.setdefault(bus.operator, []).append(transit_time)
            
        total_penalty = 0.0
        for times in operator_transit_times.values():
            if len(times) > 1:
                total_penalty += std_dev(times)
        return total_penalty

class OverallTimeScorer:
    """Measures total network efficiency using the sum of all buses' transit times."""
    def calculate(self, scenario: Scenario, timelines: dict[str, BusTimeline]) -> float:
        total_time = 0.0
        for bus in scenario.buses:
            timeline = timelines[bus.id]
            transit_time = (timeline.arrival_time - bus.departure_time).total_seconds() / 60.0
            total_time += transit_time
        return total_time

def calculate_score(scenario: Scenario, timelines: dict[str, BusTimeline]) -> dict:
    """Computes the individual penalties and the weighted overall score."""
    ind_scorer = IndividualWaitScorer()
    op_scorer = OperatorFleetScorer()
    ov_scorer = OverallTimeScorer()
    
    ind_penalty = ind_scorer.calculate(scenario, timelines)
    op_penalty = op_scorer.calculate(scenario, timelines)
    ov_penalty = ov_scorer.calculate(scenario, timelines)
    
    w_ind = scenario.weights.get("individual", 1.0)
    w_op = scenario.weights.get("operator", 1.0)
    w_ov = scenario.weights.get("overall", 1.0)
    
    weighted_score = (w_ind * ind_penalty) + (w_op * op_penalty) + (w_ov * ov_penalty)
    
    return {
        "individual": ind_penalty,
        "operator": op_penalty,
        "overall": ov_penalty,
        "total": weighted_score
    }
