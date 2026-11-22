from decimal import Decimal
from typing import Self

from Src.Core.exception import ValidationException
from Src.Dtos.turnover_balance_dto import TurnoverBalanceFilterDto, TurnoverBalanceRow
from Src.Logics.filter_prototype import FilterPrototype
from Src.Models.stock_movement_model import StockMovementModel


class TurnoverBalancePrototype:
    """Формирует ведомость по журналу складских движений."""

    def __init__(
        self,
        movements: list[StockMovementModel],
        rows: list[TurnoverBalanceRow] | None = None,
    ) -> None:
        """Сохраняет движения и строки текущей ведомости."""
        self._movements = movements.copy()
        self._rows = [] if rows is None else rows.copy()

    @property
    def data(self) -> list[TurnoverBalanceRow]:
        """Возвращает рассчитанные строки ведомости."""
        return self._rows.copy()

    def clone(self, filter_dto: TurnoverBalanceFilterDto) -> Self:
        """Создаёт прототип с ведомостью по выбранной номенклатуре и периоду."""
        start, end = filter_dto.start_date, filter_dto.end_date
        if start and end and end < start:
            raise ValidationException("end_date", "Конец периода раньше начала")

        positions = {
            move.nomenclature.id: move.nomenclature for move in self._movements
        }
        selected = FilterPrototype(positions.values()).clone(filter_dto).data
        selected_ids = {position.id for position in selected}
        movements = [
            move for move in self._movements if move.nomenclature.id in selected_ids
        ]

        rows: dict[tuple[str, str], TurnoverBalanceRow] = {}
        for move in movements:
            day = move.occurred_at.date()
            if end and day > end:
                continue
            position, warehouse = move.nomenclature, move.warehouse
            key = (warehouse.id, position.id)
            if key not in rows:
                rows[key] = TurnoverBalanceRow(
                    nomenclature_id=position.id,
                    nomenclature_name=position.name,
                    warehouse_id=warehouse.id,
                    warehouse_name=warehouse.name,
                    unit_name=position.measurement_unit.name,
                )
            row = rows[key]
            quantity = Decimal(str(move.quantity))
            if start and day < start:
                row.opening_balance += quantity
            elif quantity > 0:
                row.receipts += quantity
            else:
                row.issues -= quantity

        for row in rows.values():
            row.closing_balance = row.opening_balance + row.receipts - row.issues
        return type(self)(movements, list(rows.values()))
