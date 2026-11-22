from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from Src.Dtos.filter_dto import FilterDto


class TurnoverBalanceFilterDto(FilterDto):
    """Передаёт фильтр по номенклатуре и необязательные границы периода ОСВ."""

    start_date: date | None = None
    end_date: date | None = None


class TurnoverBalanceRow(BaseModel):
    """Хранит остатки и обороты одной позиции на одном складе."""

    nomenclature_id: str
    nomenclature_name: str
    warehouse_id: str
    warehouse_name: str
    unit_name: str
    opening_balance: Decimal = Decimal(0)
    receipts: Decimal = Decimal(0)
    issues: Decimal = Decimal(0)
    closing_balance: Decimal = Decimal(0)
