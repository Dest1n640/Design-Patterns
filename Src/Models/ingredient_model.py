from typing import Self

from Src.Core.position_type import PositionType
from Src.Core.validation import Validation
from Src.Models.measurement_unit_model import MeasurementUnitModel
from Src.Models.nomenclature_group_model import NomenclatureGroupModel
from Src.Models.nomenclature_model import NomenclatureModel
from Src.Models.recipe_component import RecipeComponent


class IngredientModel(NomenclatureModel, RecipeComponent):
    """Класс ингредиента — номенклатура с весом брутто и нетто."""

    def __init__(self) -> None:
        """Инициализирует ингредиент без заполненных обязательных полей."""
        super().__init__()
        self.__brutto: int | float | None = None
        self.__netto: int | float | None = None

    @classmethod
    def create(
        cls,
        name: str,
        full_name: str,
        group: NomenclatureGroupModel,
        measurement_unit: MeasurementUnitModel,
        position_type: PositionType,
        brutto: int | float,
        netto: int | float,
    ) -> Self:
        """Создаёт ингредиент с проверенными реквизитами и весом."""
        model = cls()
        model.name = name
        model.full_name = full_name
        model.group = group
        model.measurement_unit = measurement_unit
        model.position_type = position_type
        model.brutto = brutto
        model.netto = netto
        model.validate()
        return model

    def matches_position(self, position: NomenclatureModel) -> bool:
        """Сопоставляет старую строку рецепта без ссылки по реквизитам продукта."""
        return (
            self.name == position.name
            and self.full_name == position.full_name
            and self.group.id == position.group.id
            and self.position_type == position.position_type
        )

    @property
    def brutto(self) -> int | float:
        """Возвращает вес ингредиента брутто."""
        return self.__brutto

    @property
    def netto(self) -> int | float:
        """Возвращает вес ингредиента нетто."""
        return self.__netto

    @brutto.setter
    def brutto(self, new_brutto: int | float):
        """Устанавливает вес ингредиента брутто."""
        self.__brutto = Validation.validate_positive_number(new_brutto, "brutto")

    @netto.setter
    def netto(self, new_netto: int | float):
        """Устанавливает вес ингредиента нетто."""
        self.__netto = Validation.validate_positive_number(new_netto, "netto")

    @classmethod
    def create_margherita_ingredients(
        cls,
        groups: dict[str, NomenclatureGroupModel],
        units: dict[str, MeasurementUnitModel],
    ) -> dict[str, list[Self]]:
        """Фабричный метод: создаёт сырьё рецепта «Пицца Маргарита» из справочников."""
        gram = units["грамм"]
        milliliter = units["миллилитр"]
        pantry = groups["Бакалея"]
        dairy = groups["Молочные продукты"]
        vegetables = groups["Овощи"]
        raw = PositionType.RAW_MATERIAL

        return {
            "Тесто для пиццы": [
                cls.create(
                    "Мука пшеничная",
                    "Мука пшеничная высшего сорта",
                    pantry,
                    gram,
                    raw,
                    150,
                    150,
                ),
                cls.create(
                    "Масло оливковое",
                    "Масло оливковое Extra Virgin",
                    pantry,
                    milliliter,
                    raw,
                    5,
                    5,
                ),
                cls.create("Соль", "Соль поваренная пищевая", pantry, gram, raw, 3, 3),
                cls.create(
                    "Дрожжи сухие",
                    "Дрожжи хлебопекарные сухие",
                    pantry,
                    gram,
                    raw,
                    2,
                    2,
                ),
            ],
            "Пицца Маргарита": [
                cls.create("Томаты", "Томаты свежие", vegetables, gram, raw, 150, 150),
                cls.create(
                    "Сыр Моцарелла",
                    "Сыр Моцарелла для пиццы 45%",
                    dairy,
                    gram,
                    raw,
                    125,
                    125,
                ),
                cls.create(
                    "Масло оливковое",
                    "Масло оливковое Extra Virgin",
                    pantry,
                    milliliter,
                    raw,
                    10,
                    10,
                ),
                cls.create(
                    "Базилик", "Базилик зелёный свежий", vegetables, gram, raw, 5, 5
                ),
                cls.create("Соль", "Соль поваренная пищевая", pantry, gram, raw, 1, 1),
            ],
        }
