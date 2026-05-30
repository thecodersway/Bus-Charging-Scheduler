from dataclasses import dataclass

@dataclass
class Station:
    id: str
    type: str  # "depot" or "charging_station"
    chargers: int = 0  # 0 for depots, >=1 for charging stations
