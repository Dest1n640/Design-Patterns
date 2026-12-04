"""Юнит-тесты для конверторов Src.Logics.Convertors."""

from datetime import datetime

import pytest

from Src.Core.exception import ValidationException
from Src.Core.position_type import PositionType
from Src.Logics.Convertors.basic_serialize import BasicSerialize
from Src.Logics.Convertors.datetime_serialize import DatetimeSerialize
from Src.Logics.Convertors.enum_serialize import EnumSerialize
from Src.Logics.Convertors.reference_serialize import ReferenceSerialize
from Src.Logics.serialize_factory import SerializeFactory
from Src.Models.nomenclature_model import NomenclatureModel
from Src.Models.technological_map_model import TechnologicalMapModel


class DatedStub:
    """Заглушка с датой: среди моделей пока нет свойств типа datetime."""

    @property
    def created(self) -> datetime:
        """Возвращает дату создания."""
        return datetime(2026, 10, 21, 12, 30)

    @property
    def name(self) -> str:
        """Возвращает имя."""
        return "заглушка"


@pytest.fixture
def flour(groups, units) -> NomenclatureModel:
    """Возвращает номенклатуру «Мука» со ссылками на группу и единицу измерения."""
    return NomenclatureModel.create(
        "Мука",
        "Мука пшеничная",
        groups["Бакалея"],
        units["килограмм"],
        PositionType.RAW_MATERIAL,
    )


def test_basic_serialize__unit_with_reference__numbers_and_strings_only(units):
    """Числа и строки попадают в словарь, ссылка на базовую единицу — нет."""
    # Подготовка
    kilogram = units["килограмм"]

    # Действия
    result = BasicSerialize().convert(kilogram)

    # Проверки
    assert result == {
        "base_coefficient": 1000,
        "coefficient": 1000,
        "id": kilogram.id,
        "name": "килограмм",
    }


def test_basic_serialize__none_field__kept_as_none(units):
    """Пустое свойство (base_unit=None) попадает в словарь со значением None."""
    # Подготовка
    gram = units["грамм"]

    # Действия
    result = BasicSerialize().convert(gram)

    # Проверки
    assert result["base_unit"] is None


def test_basic_serialize__composite_fields__skipped(flour):
    """Ссылки на сущности и enum пропускаются."""
    # Подготовка
    convertor = BasicSerialize()

    # Действия
    result = convertor.convert(flour)

    # Проверки
    assert result == {
        "full_name": "Мука пшеничная",
        "id": flour.id,
        "name": "Мука",
    }


def test_datetime_serialize__date_field__iso_string():
    """Дата попадает в словарь строкой ISO 8601, остальные свойства — нет."""
    # Подготовка
    model = DatedStub()

    # Действия
    result = DatetimeSerialize().convert(model)

    # Проверки
    assert result == {"created": "2026-10-21T12:30:00"}


def test_datetime_serialize__no_dates__empty(flour):
    """У модели без дат получается пустой словарь."""
    # Подготовка
    convertor = DatetimeSerialize()

    # Действия
    result = convertor.convert(flour)

    # Проверки
    assert result == {}


def test_enum_serialize__enum_field__value(flour):
    """Enum попадает в словарь значением элемента, остальные свойства — нет."""
    # Подготовка
    convertor = EnumSerialize()

    # Действия
    result = convertor.convert(flour)

    # Проверки
    assert result == {"position_type": "raw_material"}


def test_enum_serialize__no_enums__empty(units):
    """У модели без Enum получается пустой словарь."""
    # Подготовка
    kilogram = units["килограмм"]

    # Действия
    result = EnumSerialize().convert(kilogram)

    # Проверки
    assert result == {}


def test_reference_serialize__references__nested_dicts(flour, groups, units):
    """Ссылки на сущности вкладываются в словарь целиком, со всеми полями."""
    # Подготовка
    factory = SerializeFactory()
    convertor = ReferenceSerialize(factory.convert)

    # Действия
    result = convertor.convert(flour)

    # Проверки
    assert result == {
        "group": factory.convert(groups["Бакалея"]),
        "measurement_unit": factory.convert(units["килограмм"]),
    }


def test_reference_serialize__none_reference__skipped(units):
    """Пустая ссылка (base_unit=None) в словарь не попадает."""
    # Подготовка
    convertor = ReferenceSerialize(SerializeFactory().convert)

    # Действия
    result = convertor.convert(units["грамм"])

    # Проверки
    assert result == {}


@pytest.mark.parametrize(
    "convertor",
    [
        BasicSerialize(),
        DatetimeSerialize(),
        EnumSerialize(),
        ReferenceSerialize(SerializeFactory().convert),
    ],
)
def test_convertor__none__raises(convertor):
    """None вместо объекта вызывает исключение валидации."""
    # Подготовка
    value = None

    # Действия
    with pytest.raises(ValidationException) as exc_info:
        convertor.convert(value)

    # Проверки
    assert isinstance(exc_info.value, ValidationException)


def test_serialize_factory__model__all_convertors_merged(units):
    """Словарь модели объединяет тип, простые поля и вложенные ссылки."""
    # Подготовка
    kilogram = units["килограмм"]

    # Действия
    result = SerializeFactory().convert(kilogram)

    # Проверки
    assert result == {
        "type": "MeasurementUnitModel",
        "base_coefficient": 1000,
        "base_unit": {
            "type": "MeasurementUnitModel",
            "base_coefficient": 1,
            "base_unit": None,
            "coefficient": 1,
            "id": units["грамм"].id,
            "name": "грамм",
        },
        "coefficient": 1000,
        "id": kilogram.id,
        "name": "килограмм",
    }


def test_serialize_factory__datetime__merged():
    """Дата попадает в общий словарь вместе с простыми полями."""
    # Подготовка
    model = DatedStub()

    # Действия
    result = SerializeFactory().convert(model)

    # Проверки
    assert result == {
        "type": "DatedStub",
        "created": "2026-10-21T12:30:00",
        "name": "заглушка",
    }


def test_serialize_factory__list__list_of_dicts(units):
    """Список объектов превращается в список словарей в том же порядке."""
    # Подготовка
    models = list(units.values())

    # Действия
    result = SerializeFactory().convert(models)

    # Проверки
    assert [item["name"] for item in result] == list(units)


def test_serialize_factory__dict__dict_of_dicts(units):
    """Словарь объектов превращается в словарь словарей с теми же ключами."""
    # Подготовка
    convertor = SerializeFactory()

    # Действия
    result = convertor.convert(units)

    # Проверки
    assert {key: item["name"] for key, item in result.items()} == {
        key: unit.name for key, unit in units.items()
    }


def test_serialize_factory__composite__structure_kept(groups, units):
    """Вложенные списки сохраняют структуру: карта → блюда → состав."""
    # Подготовка
    recipe = TechnologicalMapModel.create_technological_map(groups, units)
    factory = SerializeFactory()

    # Действия
    result = factory.convert(recipe)

    # Проверки
    assert set(result) == {"type", "dishes", "id", "name"}
    dough, pizza = result["dishes"]
    assert set(dough) == {"type", "id", "ingredients", "name", "nomenclature", "recipe"}
    assert pizza["ingredients"][0] == dough
    assert dough["ingredients"][0] == {
        "type": "IngredientModel",
        "brutto": 150,
        "full_name": "Мука пшеничная высшего сорта",
        "group": factory.convert(groups["Бакалея"]),
        "id": recipe.dishes[0].ingredients[0].id,
        "measurement_unit": factory.convert(units["грамм"]),
        "name": "Мука пшеничная",
        "netto": 150,
        "nomenclature": None,
        "position_type": "raw_material",
    }


def test_serialize_factory__none__raises():
    """None вместо объекта вызывает исключение валидации."""
    # Подготовка
    factory = SerializeFactory()

    # Действия
    with pytest.raises(ValidationException) as exc_info:
        factory.convert(None)

    # Проверки
    assert isinstance(exc_info.value, ValidationException)
