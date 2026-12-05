from abc import abstractmethod

from Src.Core.abstract_model import AbstractModel
from Src.Core.exception import ValidationException
from Src.Models.nomenclature_model import NomenclatureModel


class RecipeComponent(AbstractModel):
    """Связь компонента рецепта с позицией справочника."""

    _nomenclature: NomenclatureModel | None

    def needs_nomenclature(self) -> bool:
        """Показывает, что ссылка отсутствовала и её ещё нужно сопоставить."""
        return not hasattr(self, "_nomenclature")

    def field_values(self) -> dict[str, object]:
        values = super().field_values()
        if self.needs_nomenclature():
            del values["nomenclature"]
        return values

    @abstractmethod
    def matches_position(self, position: NomenclatureModel) -> bool:
        """Сопоставляет компонент старого формата со справочником."""

    def bind_nomenclature(self, positions: list[NomenclatureModel]) -> None:
        """Восстанавливает отсутствующую ссылку при однозначном совпадении."""
        if self.needs_nomenclature():
            matches = [
                position for position in positions if self.matches_position(position)
            ]
            if len(matches) == 1:
                self.nomenclature = matches[0]

    @property
    def nomenclature(self) -> NomenclatureModel | None:
        """Позиция справочника для ингредиента или полуфабриката."""
        return getattr(self, "_nomenclature", None)

    @nomenclature.setter
    def nomenclature(self, value: NomenclatureModel | None) -> None:
        """Привязывает компонент рецепта к позиции справочника."""
        if value is not None and type(value) is not NomenclatureModel:
            raise ValidationException("nomenclature", "Ожидается позиция справочника")
        self._nomenclature = value
