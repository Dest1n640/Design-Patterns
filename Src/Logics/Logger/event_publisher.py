from datetime import UTC, datetime

from Src.Core.abstract_observer import AbstractObserver
from Src.Core.event_type import EventType
from Src.Dtos.log_event import LogEvent


class EventPublisher:
    """Рассылает события зарегистрированным наблюдателям."""

    def __init__(self) -> None:
        """Создаёт пустой список наблюдателей."""
        self._observers: list[AbstractObserver] = []

    def subscribe(self, observer: AbstractObserver) -> None:
        """Регистрирует наблюдателя один раз."""
        if observer not in self._observers:
            self._observers.append(observer)

    def unsubscribe(self, observer: AbstractObserver) -> None:
        """Удаляет наблюдателя из списка подписчиков."""
        if observer in self._observers:
            self._observers.remove(observer)

    def publish(self, event_type: EventType, **details: str | int | float) -> None:
        """Передаёт событие наблюдателям, подписанным на момент публикации."""
        event = LogEvent(event_type, datetime.now(UTC), details)
        for observer in self._observers.copy():
            observer.handle(event)
