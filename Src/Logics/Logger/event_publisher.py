from datetime import UTC, datetime

from Src.Core.event_type import EventType
from Src.Core.observable import Observable
from Src.Dtos.log_event import LogEvent


class EventPublisher(Observable[LogEvent]):
    """Рассылает события зарегистрированным наблюдателям."""

    def publish(self, event_type: EventType, **details: str | int | float) -> None:
        """Передаёт событие наблюдателям, подписанным на момент публикации."""
        self.notify(LogEvent(event_type, datetime.now(UTC), details))
