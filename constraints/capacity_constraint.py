from models.scenario import Scenario
from scheduler.simulator import BusTimeline

class CapacityConstraint:
    def validate_all(self, scenario: Scenario, timelines: dict[str, BusTimeline]) -> bool:
        """
        Validates that at any point in time, the number of buses charging
        at a station does not exceed its charger capacity.
        """
        events_by_station = {}
        for bus_id, timeline in timelines.items():
            for event in timeline.events:
                if event.event_type in ("START_CHARGE", "END_CHARGE"):
                    events_by_station.setdefault(event.location, []).append((
                        event.time, 
                        1 if event.event_type == "START_CHARGE" else -1
                    ))
                    
        # Get total chargers for each station
        station_chargers = {n.id: n.chargers for n in scenario.route.nodes if n.type == "charging_station"}
        
        for station_id, events in events_by_station.items():
            # Sort events chronologically. 
            # If times are identical, process END_CHARGE (-1) before START_CHARGE (+1)
            events.sort(key=lambda x: (x[0], x[1]))
            
            capacity = station_chargers.get(station_id, 0)
            current_charging = 0
            for time, delta in events:
                current_charging += delta
                if current_charging > capacity:
                    return False
        return True
