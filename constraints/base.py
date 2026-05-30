from models.scenario import Scenario
from scheduler.simulator import BusTimeline

class BaseConstraint:
    def validate(self, scenario: Scenario, bus_id: str, timeline: BusTimeline) -> bool:
        """
        Validates if a single bus's timeline satisfies the constraint.
        Returns True if valid, False otherwise.
        """
        raise NotImplementedError
