from constraints.base import BaseConstraint
from models.scenario import Scenario
from scheduler.simulator import BusTimeline

class RouteConstraint(BaseConstraint):
    def validate(self, scenario: Scenario, bus_id: str, timeline: BusTimeline) -> bool:
        """Verifies that the bus starts and ends at the correct depots and visits stations in order."""
        # Find the bus
        bus = next((b for b in scenario.buses if b.id == bus_id), None)
        if not bus:
            return False
            
        if not timeline.events:
            return False
            
        # Verify first event is departure from origin
        first_event = timeline.events[0]
        if first_event.event_type != "DEPART" or first_event.location != bus.origin:
            return False
            
        # Verify last event is arrival at destination
        last_event = timeline.events[-1]
        if last_event.event_type != "ARRIVE_DEST" or last_event.location != bus.destination:
            return False
            
        # Verify traversal index in route order
        nodes = scenario.route.nodes
        node_ids = [n.id for n in nodes]
        
        try:
            origin_idx = node_ids.index(bus.origin)
            dest_idx = node_ids.index(bus.destination)
        except ValueError:
            return False
        
        last_idx = origin_idx
        for event in timeline.events:
            if event.event_type in ("DEPART", "ARRIVE", "ARRIVE_DEST"):
                try:
                    curr_idx = node_ids.index(event.location)
                except ValueError:
                    return False
                
                # Check ordering
                if origin_idx < dest_idx:
                    # Outbound: index must be monotonically non-decreasing
                    if curr_idx < last_idx:
                        return False
                else:
                    # Inbound: index must be monotonically non-increasing
                    if curr_idx > last_idx:
                        return False
                last_idx = curr_idx
        return True
