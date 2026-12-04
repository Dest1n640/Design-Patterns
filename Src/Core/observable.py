from Src.Core.abstract_observer import AbstractObserver


class Observable[T]:
    """Уведомляет подписчиков о событии."""

    def __init__(self) -> None:
        """Создаёт пустой список наблюдателей."""
        self._observers: list[AbstractObserver[T]] = []

    def subscribe(self, observer: AbstractObserver[T]) -> None:
        """Регистрирует наблюдателя один раз."""
        if observer not in self._observers:
            self._observers.append(observer)

    def unsubscribe(self, observer: AbstractObserver[T]) -> None:
        """Удаляет наблюдателя из списка подписчиков."""
        if observer in self._observers:
            self._observers.remove(observer)

    def notify(self, event: T) -> None:
        """Передаёт событие подписчикам, зарегистрированным к моменту вызова."""
        for observer in self._observers.copy():
            observer.handle(event)
