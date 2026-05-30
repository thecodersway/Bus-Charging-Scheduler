from dataclasses import dataclass
from models.station import Station

@dataclass
class Route:
    nodes: list[Station]
    distances: list[int]  # Distance between adjacent nodes in order: distances[i] is between nodes[i] and nodes[i+1]
