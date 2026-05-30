from dataclasses import dataclass, field
from datetime import datetime, timedelta
import heapq
from typing import List, Dict

from models.scenario import Scenario
from models.bus import Bus

@dataclass
class ChargingPlan:
    bus_id: str
    charging_stations: list[str]  # e.g., ["A", "C"]

@dataclass
class TimelineEvent:
    event_type: str  # "DEPART", "ARRIVE", "START_CHARGE", "END_CHARGE", "ARRIVE_DEST"
    location: str
    time: datetime
    battery_soc_km: float

@dataclass
class BusTimeline:
    bus_id: str
    events: list[TimelineEvent] = field(default_factory=list)
    total_wait_min: float = 0.0
    arrival_time: datetime = None

class SimulationEvent:
    def __init__(self, time: datetime, bus_id: str, event_type: str, location: str, battery_soc_km: float):
        self.time = time
        self.bus_id = bus_id
        self.event_type = event_type
        self.location = location
        self.battery_soc_km = battery_soc_km

    def __lt__(self, other):
        if self.time != other.time:
            return self.time < other.time
        # Deterministic tie-breaking by bus ID
        return self.bus_id < other.bus_id

def get_segment_distance(scenario: Scenario, from_node: str, to_node: str) -> float:
    """Calculates route distance between two nodes in the network."""
    nodes = scenario.route.nodes
    node_ids = [n.id for n in nodes]
    
    try:
        idx_from = node_ids.index(from_node)
        idx_to = node_ids.index(to_node)
    except ValueError:
        raise ValueError(f"Nodes {from_node} or {to_node} not in route.")
        
    if idx_from < idx_to:
        return sum(scenario.route.distances[idx_from:idx_to])
    else:
        return sum(scenario.route.distances[idx_to:idx_from])

def simulate(scenario: Scenario, plans: dict[str, ChargingPlan]) -> dict[str, BusTimeline]:
    """
    Simulates the scenario with the given charging plans chronologically.
    Returns a dictionary of bus_id -> BusTimeline.
    """
    battery_range = scenario.config.get("battery_range_km", 240)
    charging_duration = scenario.config.get("charging_duration_min", 25)
    bus_speed = scenario.config.get("bus_speed_kmh", 60)
    
    # 1. Initialize station state
    # Map station ID to charger capacity and queue
    station_chargers = {}
    station_queues = {}
    station_busy_chargers = {}
    for node in scenario.route.nodes:
        if node.type == "charging_station":
            station_chargers[node.id] = node.chargers
            station_busy_chargers[node.id] = 0
            station_queues[node.id] = []
            
    # 2. Build full path itinerary for each bus
    # Full path includes origin, then stations to stop and charge, then destination
    bus_itineraries = {}
    for bus in scenario.buses:
        plan = plans.get(bus.id)
        charging_stops = plan.charging_stations if plan else []
        bus_itineraries[bus.id] = [bus.origin] + charging_stops + [bus.destination]
        
    # Keep track of the current leg index for each bus
    bus_current_leg = {bus.id: 0 for bus in scenario.buses}
    
    # Track the event timeline logs for each bus
    bus_timelines = {bus.id: BusTimeline(bus_id=bus.id, events=[]) for bus in scenario.buses}
    
    # Track arrival times to calculate wait times
    # Map (bus_id, station_id) -> arrival datetime
    arrival_times = {}

    # 3. Create the event queue
    event_queue = []
    
    # Schedule initial departure events for all buses
    for bus in scenario.buses:
        initial_event = SimulationEvent(
            time=bus.departure_time,
            bus_id=bus.id,
            event_type="DEPART",
            location=bus.origin,
            battery_soc_km=float(battery_range)
        )
        heapq.heappush(event_queue, initial_event)
        
    # 4. Simulation loop
    while event_queue:
        event = heapq.heappop(event_queue)
        bus_id = event.bus_id
        current_time = event.time
        location = event.location
        soc = event.battery_soc_km
        event_type = event.event_type
        
        # Log event in the bus timeline
        bus_timelines[bus_id].events.append(TimelineEvent(
            event_type=event_type,
            location=location,
            time=current_time,
            battery_soc_km=soc
        ))
        
        itinerary = bus_itineraries[bus_id]
        leg_idx = bus_current_leg[bus_id]
        
        if event_type == "DEPART":
            # Determine next stop
            next_stop = itinerary[leg_idx + 1]
            dist = get_segment_distance(scenario, location, next_stop)
            
            # Compute travel duration (minutes)
            travel_time_min = dist / (bus_speed / 60.0)
            arrival_time = current_time + timedelta(minutes=travel_time_min)
            new_soc = soc - dist
            
            # Schedule arrival
            arrive_event = SimulationEvent(
                time=arrival_time,
                bus_id=bus_id,
                event_type="ARRIVE",
                location=next_stop,
                battery_soc_km=new_soc
            )
            heapq.heappush(event_queue, arrive_event)
            
        elif event_type == "ARRIVE":
            # If we reached the destination
            if location == itinerary[-1]:
                dest_event = SimulationEvent(
                    time=current_time,
                    bus_id=bus_id,
                    event_type="ARRIVE_DEST",
                    location=location,
                    battery_soc_km=soc
                )
                heapq.heappush(event_queue, dest_event)
            else:
                # We reached a charging station
                # Record arrival time for wait time computation
                arrival_times[(bus_id, location)] = current_time
                
                # Check charger availability
                total_chargers = station_chargers[location]
                busy = station_busy_chargers[location]
                
                if busy < total_chargers:
                    station_busy_chargers[location] += 1
                    start_charge_event = SimulationEvent(
                        time=current_time,
                        bus_id=bus_id,
                        event_type="START_CHARGE",
                        location=location,
                        battery_soc_km=soc
                    )
                    heapq.heappush(event_queue, start_charge_event)
                else:
                    station_queues[location].append((bus_id, soc))
                    
        elif event_type == "START_CHARGE":
            # Calculate wait time
            arr_time = arrival_times.get((bus_id, location))
            if arr_time:
                wait_min = (current_time - arr_time).total_seconds() / 60.0
                bus_timelines[bus_id].total_wait_min += wait_min
                
            # Schedule end of charging
            end_charge_time = current_time + timedelta(minutes=charging_duration)
            end_charge_event = SimulationEvent(
                time=end_charge_time,
                bus_id=bus_id,
                event_type="END_CHARGE",
                location=location,
                battery_soc_km=soc
            )
            heapq.heappush(event_queue, end_charge_event)
            
        elif event_type == "END_CHARGE":
            # Battery is now full
            new_soc = float(battery_range)
            
            # Prepare to depart (advance itinerary leg index)
            bus_current_leg[bus_id] += 1
            
            # Schedule departure
            depart_event = SimulationEvent(
                time=current_time,
                bus_id=bus_id,
                event_type="DEPART",
                location=location,
                battery_soc_km=new_soc
            )
            heapq.heappush(event_queue, depart_event)
            
            # Release charger and process queue
            station_busy_chargers[location] -= 1
            if station_queues[location]:
                next_bus_id, next_bus_soc = station_queues[location].pop(0)
                station_busy_chargers[location] += 1
                next_start_event = SimulationEvent(
                    time=current_time,
                    bus_id=next_bus_id,
                    event_type="START_CHARGE",
                    location=location,
                    battery_soc_km=next_bus_soc
                )
                heapq.heappush(event_queue, next_start_event)
                
        elif event_type == "ARRIVE_DEST":
            bus_timelines[bus_id].arrival_time = current_time

    return bus_timelines
