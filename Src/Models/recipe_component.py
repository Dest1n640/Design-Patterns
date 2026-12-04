from abc import ABC, abstractmethod

from Src.Core.exception import ValidationException
from Src.Models.nomenclature_model import NomenclatureModel


class RecipeComponent(ABC):
    """Связь компонента рецепта с позицией справочника."""

    __nomenclature: NomenclatureModel | None = None

    @abstractmethod
    def matches_position(self, position: NomenclatureModel) -> bool:
        """Сопоставляет компонент старого формата со справочником."""

    def bind_nomenclature(self, positions: list[NomenclatureModel]) -> None:
        """Восстанавливает отсутствующую ссылку при однозначном совпадении."""
        if self.nomenclature is None:
            matches = [
                position for position in positions if self.matches_position(position)
            ]
            if len(matches) == 1:
                self.nomenclature = matches[0]

    @property
    def nomenclature(self) -> NomenclatureModel | None:
        """Позиция справочника для ингредиента или полуфабриката."""
        return self.__nomenclature

    @nomenclature.setter
    def nomenclature(self, value: NomenclatureModel | None) -> None:
        """Привязывает компонент рецепта к позиции справочника."""
        if value is not None and type(value) is not NomenclatureModel:
            raise ValidationException("nomenclature", "Ожидается позиция справочника")
        self.__nomenclature = value
