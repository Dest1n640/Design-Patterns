from abc import ABC, abstractmethod


class AbstractObserver(ABC):
    """Интерфейс подписчика на события приложения."""

    @abstractmethod
    def handle(self, event: object) -> None:
        """Обрабатывает опубликованное событие."""
