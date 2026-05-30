import json
import os
from dataclasses import dataclass
from datetime import datetime, date
from models.bus import Bus
from models.station import Station
from models.route import Route

@dataclass
class Scenario:
    name: str
    config: dict
    weights: dict
    route: Route
    buses: list[Bus]

def load_scenario(scenario_name: str, data_dir: str = None) -> Scenario:
    """Loads a scenario JSON file by name or file path."""
    if data_dir is None:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        data_dir = os.path.join(os.path.dirname(current_dir), "data")
    
    # Allow loading by name (e.g. "scenario1") or full file name
    if not scenario_name.endswith(".json"):
        file_path = os.path.join(data_dir, f"{scenario_name}.json")
    else:
        file_path = os.path.join(data_dir, scenario_name)
        
    if not os.path.exists(file_path):
        if os.path.exists(scenario_name):
            file_path = scenario_name
        else:
            raise FileNotFoundError(f"Scenario file not found at {file_path}")
        
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    config = data.get("config", {})
    weights = data.get("weights", {})
    
    # Parse route
    route_data = data.get("route", {})
    nodes = []
    for node_data in route_data.get("nodes", []):
        nodes.append(Station(
            id=node_data["id"],
            type=node_data["type"],
            chargers=node_data.get("chargers", 0)
        ))
    distances = route_data.get("distances", [])
    route = Route(nodes=nodes, distances=distances)
    
    # Parse buses
    buses = []
    base_date = date(2026, 5, 30)  # Reference date for departures
    for bus_data in data.get("buses", []):
        time_str = bus_data["departure_time"]
        hours, minutes = map(int, time_str.split(":"))
        dep_time = datetime(base_date.year, base_date.month, base_date.day, hours, minutes)
        
        origin = bus_data["origin"]
        destination = bus_data["destination"]
        direction = f"{origin}->{destination}"
        
        buses.append(Bus(
            id=bus_data["id"],
            operator=bus_data["operator"],
            origin=origin,
            destination=destination,
            departure_time=dep_time,
            direction=direction
        ))
        
    return Scenario(
        name=data.get("name", scenario_name),
        config=config,
        weights=weights,
        route=route,
        buses=buses
    )
