from pydantic import BaseModel

from Src.Core.abstract_model import AbstractModel
from Src.Core.common import Common
from Src.Core.filter_type import FilterType


class FilterItem(BaseModel):
    """Задаёт поле, оператор и строковое значение для одного условия."""

    field: str
    filter_type: FilterType
    value: str


class FilterDto(BaseModel):
    """Передаёт список условий фильтрации."""

    filters: list[FilterItem]

    def invalid_fields(self, model_type: type[AbstractModel]) -> list[tuple[int, str]]:
        """Возвращает номера условий с путями к недоступным полям модели."""
        invalid = []
        for index, item in enumerate(self.filters):
            *path, name = item.field.split(".")
            fields = Common.get_fields_at_path(model_type, path)
            if str not in fields.get(name, set()):
                invalid.append((index, item.field))
        return invalid


class FilterFieldsDto(BaseModel):
    """Описывает доступные поля, вложенные связи и операторы фильтрации."""

    fields: list[str]
    nested: list[str]
    operators: list[FilterType]
