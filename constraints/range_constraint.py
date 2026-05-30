from constraints.base import BaseConstraint
from models.scenario import Scenario
from scheduler.simulator import BusTimeline

class RangeConstraint(BaseConstraint):
    def validate(self, scenario: Scenario, bus_id: str, timeline: BusTimeline) -> bool:
        """Verifies that the bus battery SoC never drops below 0 during its journey."""
        for event in timeline.events:
            if event.battery_soc_km < 0:
                return False
        return True
