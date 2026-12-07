from Src.Core.abstract_observer import AbstractObserver


class Observable:
    """Уведомляет подписчиков о событии."""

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

    def notify(self, event: object) -> None:
        """Передаёт событие подписчикам, зарегистрированным к моменту вызова."""
        for observer in self._observers.copy():
            observer.handle(event)
