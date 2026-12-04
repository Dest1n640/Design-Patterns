from dataclasses import dataclass
from datetime import datetime

from Src.Core.event_type import EventType


@dataclass(frozen=True, slots=True)
class LogEvent:
    """Событие, которое издатель передаёт наблюдателям."""

    event_type: EventType
    occurred_at: datetime
    details: dict[str, str | int | float]
