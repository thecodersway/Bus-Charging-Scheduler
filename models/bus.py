from dataclasses import dataclass
from datetime import datetime

@dataclass
class Bus:
    id: str
    operator: str
    origin: str
    destination: str
    departure_time: datetime
    direction: str = None  # Inferred direction, e.g., "Bengaluru->Kochi"
