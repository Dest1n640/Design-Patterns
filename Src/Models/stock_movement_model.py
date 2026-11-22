from datetime import datetime
from typing import Self

from Src.Core.abstract_model import AbstractModel
from Src.Core.exception import ValidationException
from Src.Core.validation import Validation
from Src.Models.nomenclature_model import NomenclatureModel
from Src.Models.warehouse_model import WarehouseModel


class StockMovementModel(AbstractModel):
    """Запись складского движения с количеством со знаком."""

    def __init__(self) -> None:
        """Инициализирует движение без заполненных обязательных полей."""
        super().__init__()
        self.__nomenclature: NomenclatureModel | None = None
        self.__warehouse: WarehouseModel | None = None
        self.__occurred_at: datetime | None = None
        self.__quantity: int | float | None = None

    @classmethod
    def create(
        cls,
        nomenclature: NomenclatureModel,
        warehouse: WarehouseModel,
        occurred_at: datetime,
        quantity: int | float,
    ) -> Self:
        """Создаёт движение с проверенными значениями."""
        movement = cls()
        movement.nomenclature = nomenclature
        movement.warehouse = warehouse
        movement.occurred_at = occurred_at
        movement.quantity = quantity
        return movement

    @property
    def nomenclature(self):
        """Возвращает позицию движения."""
        return self.__nomenclature

    @nomenclature.setter
    def nomenclature(self, value: NomenclatureModel) -> None:
        """Устанавливает позицию движения."""
        self.__nomenclature = Validation.validate_instance(
            value, NomenclatureModel, "nomenclature", "Номенклатура указана некорректно"
        )

    @property
    def warehouse(self):
        """Возвращает склад движения."""
        return self.__warehouse

    @warehouse.setter
    def warehouse(self, value: WarehouseModel) -> None:
        """Устанавливает склад движения."""
        self.__warehouse = Validation.validate_instance(
            value, WarehouseModel, "warehouse", "Склад указан некорректно"
        )

    @property
    def occurred_at(self):
        """Возвращает дату и время движения."""
        return self.__occurred_at

    @occurred_at.setter
    def occurred_at(self, value: datetime) -> None:
        """Устанавливает дату и время движения."""
        self.__occurred_at = Validation.validate_instance(
            value, datetime, "occurred_at", "Ожидается дата и время движения"
        )

    @property
    def quantity(self):
        """Возвращает количество прихода со знаком плюс и расхода со знаком минус."""
        return self.__quantity

    @quantity.setter
    def quantity(self, value: int | float) -> None:
        """Устанавливает конечное ненулевое количество движения."""
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ValidationException("quantity", "Ожидается число")
        Validation.validate_positive_number(abs(value), "quantity")
        self.__quantity = value
