from abc import ABC, abstractmethod


class AbstractObserver[T](ABC):
    """Интерфейс подписчика на события приложения."""

    @abstractmethod
    def handle(self, event: T) -> None:
        """Обрабатывает опубликованное событие."""
