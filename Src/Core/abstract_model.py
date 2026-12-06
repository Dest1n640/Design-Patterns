from abc import ABC
from typing import Self
from uuid import uuid4

from Src.Core.common import Common
from Src.Core.exception import ValidationException
from Src.Core.validation import Validation


# Намеренно без абстрактных методов: класс — только маркер "не создавать напрямую".
class AbstractModel(ABC):  # noqa: B024
    """Абстрактный базовый класс для идентифицируемых сущностей."""

    def __init__(self) -> None:
        """Инициализирует базовый экземпляр сущности."""
        self.__id = str(uuid4())

    @property
    def id(self) -> str:
        """Возвращает уникальный идентификатор сущности."""
        return self.__id

    @id.setter
    def id(self, new_id: str) -> None:
        """Устанавливает идентификатор — нужен при загрузке сущности из файла."""
        self.__id = Validation.validate_string(new_id, "id")

    def __eq__(self, other: Self):
        """Сравнивает сущности по id."""
        return self.id == other.id

    def replace_state(self, source: Self) -> None:
        """Принимает проверенное состояние модели того же класса, сохраняя ссылки."""
        if type(source) is not type(self):
            raise ValidationException("source", "Типы моделей должны совпадать")
        self.__dict__ = source.__dict__.copy()

    def clone(self) -> Self:
        """Копирует модель, сохраняя её код и ссылки на вложенные объекты."""
        model = type(self)()
        model.replace_state(self)
        return model

    def omitted_fields(self) -> tuple[str, ...]:
        """Поля, которые модель сохраняет только после явного присваивания."""
        return ()

    def field_values(self) -> dict[str, object]:
        """Возвращает заданные значения свойств с сеттерами."""
        omitted = self.omitted_fields()
        return {
            field: getattr(self, field)
            for field in Common.get_field_types(type(self))
            if field not in omitted
        }

    def validate(self) -> None:
        """Проверяет заполненность и значения всех свойств через их сеттеры."""
        for field, value in self.field_values().items():
            setattr(self, field, value)
