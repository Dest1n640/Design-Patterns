from abc import ABC, abstractmethod

from Src.Dtos.log_event import LogEvent


class AbstractObserver(ABC):
    """Интерфейс подписчика на события приложения."""

    @abstractmethod
    def handle(self, event: LogEvent) -> None:
        """Обрабатывает опубликованное событие."""
