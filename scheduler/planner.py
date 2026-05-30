from models.scenario import Scenario
from models.bus import Bus

def generate_valid_paths(scenario: Scenario, bus: Bus) -> list[list[str]]:
    """
    Generates all valid sequences of charging stations for a given bus.
    
    A sequence is valid if:
    1. The distance from origin to the first charging station <= battery range.
    2. The distance between consecutive charging stations in the plan <= battery range.
    3. The distance from the last charging station to the destination <= battery range.
    4. The stations are visited in the route order (no backtracking).
    """
    route = scenario.route
    nodes = route.nodes
    distances = route.distances
    
    origin = bus.origin
    dest = bus.destination
    
    # Map node IDs to indices
    node_ids = [n.id for n in nodes]
    try:
        origin_idx = node_ids.index(origin)
        dest_idx = node_ids.index(dest)
    except ValueError:
        raise ValueError(f"Origin '{origin}' or destination '{dest}' not found in route nodes.")
        
    # Get nodes and distances in the travel direction
    if origin_idx < dest_idx:
        # Outbound (forward traversal)
        traversal = nodes[origin_idx:dest_idx+1]
        trav_distances = distances[origin_idx:dest_idx]
    else:
        # Inbound (reverse traversal)
        traversal = list(reversed(nodes[dest_idx:origin_idx+1]))
        # Reverse segment distances list correspondingly
        trav_distances = list(reversed(distances[dest_idx:origin_idx]))
        
    # Identify charging stations along the route in traversal order
    # (excluding origin and destination)
    charging_nodes = [n for n in traversal[1:-1] if n.type == "charging_station"]
    
    # Pre-calculate distances between any two nodes in traversal order
    def get_distance(node_a_id: str, node_b_id: str) -> int:
        idx_a = [n.id for n in traversal].index(node_a_id)
        idx_b = [n.id for n in traversal].index(node_b_id)
        if idx_a > idx_b:
            idx_a, idx_b = idx_b, idx_a
        return sum(trav_distances[idx_a:idx_b])
        
    battery_range = scenario.config.get("battery_range_km", 240)
    valid_paths = []
    
    def dfs(current_node_id: str, remaining_stations: list, current_path: list):
        # If we can reach the destination directly from current node, the path is complete & valid
        if get_distance(current_node_id, dest) <= battery_range:
            valid_paths.append(current_path.copy())
            
        # Try checking subsequent stations
        for i, next_station in enumerate(remaining_stations):
            dist = get_distance(current_node_id, next_station.id)
            if dist <= battery_range:
                current_path.append(next_station.id)
                dfs(next_station.id, remaining_stations[i+1:], current_path)
                current_path.pop()
            else:
                # Since distances are monotonic, we can prune if the next station is unreachable
                break
                
    dfs(origin, charging_nodes, [])
    return valid_paths
