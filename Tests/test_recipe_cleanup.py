from pathlib import Path
from shutil import copyfile

import pytest

from Src.Core.exception import (
    ConflictException,
    PersistenceException,
    ValidationException,
)
from Src.Dtos.entity_deletion import EntityDeletion
from Src.Logics.deserialize_factory import DeserializeFactory
from Src.Logics.entity_service import EntityService
from Src.Logics.serialize_factory import SerializeFactory
from Src.Logics.storage_manager import StorageManager
from Src.Models.dish_model import DishModel
from Src.Models.settings_model import SettingsModel
from Src.Models.technological_map_model import TechnologicalMapModel


@pytest.fixture
def recipes(tmp_path):
    """Открывает отдельную копию старого снимка без ссылок на номенклатуру."""
    path = tmp_path / "storage.json"
    copyfile(Path(__file__).resolve().parents[1] / "tmp/storage.json", path)
    storage = StorageManager()
    storage.read(str(path))
    return storage, path


def test_cleanup__shared_recipes_and_last_ingredient__saved_and_logged(
    recipes, journal
):
    """Общие блюда очищаются один раз, включая последнюю и повторяющуюся строку."""
    # Подготовка
    storage, path = recipes
    service = EntityService(storage)
    salt = next(item for item in storage.nomenclature if item.name == "Соль")
    ingredient = next(
        i for i in storage.get_entities("ingredients") if i.nomenclature is salt
    )
    dish = service.create(
        DishModel.create("Смесь", [ingredient, ingredient], "Смешать")
    )
    for name in ("Первая карта", "Вторая карта"):
        service.create(TechnologicalMapModel.create(name, [dish]))
    duplicate = salt.clone()
    duplicate.id = "other-salt"
    duplicate = service.create(duplicate)
    other = ingredient.clone()
    other.id = "other-ingredient"
    other.nomenclature = duplicate
    unrelated = service.create(DishModel.create("Другая смесь", [other], "Смешать"))
    renamed = salt.clone()
    renamed.name = "Соль для кухни"
    service.update("nomenclature", salt.id, renamed)

    # Действия
    service.delete("nomenclature", salt.id)
    StorageManager._instance = None
    restored = StorageManager()
    restored.read(str(path))

    # Проверки
    assert storage.find_model(salt.id) is None and restored.find_model(salt.id) is None
    assert dish.ingredients == []
    assert restored.get_entity("ingredients", ingredient.id).nomenclature is None
    assert [
        card.dishes[0].ingredients for card in restored.technological_maps[-2:]
    ] == [[], []]
    assert (
        restored.get_entity("dishes", unrelated.id).ingredients[0].nomenclature.id
        == duplicate.id
    )
    dough, pizza = restored.technological_maps[0].dishes
    assert pizza.ingredients[0] is dough
    assert all(i.name != "Соль" for d in (dough, pizza) for i in d.ingredients)
    changes = [
        entry["details"]
        for entry in journal()
        if entry["event_type"] == "recipe_cleaned"
    ]
    assert all(entry["nomenclature_id"] == salt.id for entry in changes)
    assert sorted((e["dish_id"], e["removed_count"]) for e in changes) == sorted(
        [(dough.id, 1), (pizza.id, 1), (dish.id, 2)]
    )


def test_cleanup__semi_finished_position__removed_from_parent_only(recipes):
    """Полуфабрикат пропадает из состава пиццы, его собственный рецепт сохраняется."""
    # Подготовка
    storage, _ = recipes
    dough, pizza = storage.technological_maps[0].dishes
    position = dough.nomenclature

    # Действия
    EntityService(storage).delete("nomenclature", position.id)

    # Проверки
    assert dough not in pizza.ingredients
    assert dough in storage.technological_maps[0].dishes
    assert dough.ingredients


@pytest.mark.parametrize("failure", ["stock_reference", "save_error"])
def test_cleanup__delete_failure__recipes_and_file_preserved(
    tmp_path, failure, monkeypatch, journal
):
    """Складская ссылка и ошибка записи отменяют очистку всех блюд."""
    # Подготовка
    path = tmp_path / "storage.json"
    storage = StorageManager()
    settings = SettingsModel()
    settings.first_start = True
    storage.start(settings, str(path))
    if failure == "stock_reference":
        position = storage.stock_movements[0].nomenclature
        error = ConflictException
    else:
        position = next(p for p in storage.nomenclature if p.name == "Соль")

        def fail_replace(*args):
            raise OSError("Ошибка записи")

        monkeypatch.setattr("Src.Logics.storage_manager.os.replace", fail_replace)
        error = PersistenceException
    before = path.read_bytes()
    dishes = storage.get_entities("dishes")
    compositions = [d.ingredients for d in dishes]
    linked = [
        i for i in storage.get_entities("ingredients") if i.nomenclature is position
    ]
    count = storage.get_reference_count(position.id)

    # Действия
    with pytest.raises(error):
        EntityService(storage).delete("nomenclature", position.id)

    # Проверки
    assert path.read_bytes() == before
    assert storage.get_reference_count(position.id) == count
    assert [d.ingredients for d in dishes] == compositions
    assert linked and all(i.nomenclature is position for i in linked)
    assert not any(
        e["event_type"] in ("recipe_cleaned", "entity_deleted") for e in journal()
    )


def test_service__missing_ingredients__dish_rejected():
    storage = StorageManager()
    dish = DishModel()
    dish.name = "Смесь"
    dish.recipe = "Смешать"

    with pytest.raises(ValidationException) as error:
        EntityService(storage).create(dish)

    assert error.value.field == "ingredients"
    assert storage.find_model(dish.id) is None


def test_deletion__invalid_changes__original_preserved():
    model = DishModel.create("Смесь", [], "Смешать")
    deletion = EntityDeletion(model)
    with pytest.raises(ValidationException):
        deletion.model = None
    assert deletion.model is model

    for name, value in (("unknown", "Поле"), ("ingredients", None)):
        with pytest.raises(ValidationException):
            deletion.set_field(model, name, value)
    assert deletion.replacements == {}

    deletion.set_field(model, "recipe", "Перемешать")
    saved = deletion.replacements
    deletion.replacements = saved
    saved.clear()
    with pytest.raises(ValidationException):
        deletion.replacements = {model.id: (model, model)}
    assert model.recipe == "Смешать"
    assert deletion.replacements[model.id][1].recipe == "Перемешать"


def test_cleanup__legacy_reference__only_explicit_changes_conflict(recipes):
    storage, _ = recipes
    row = next(
        item for item in storage.get_entities("ingredients") if item.nomenclature
    )
    source = SerializeFactory().convert(row)
    del source["nomenclature"]
    factory = DeserializeFactory(storage.find_model)

    assert factory.convert(source) is row
    with pytest.raises(ConflictException):
        factory.convert(source | {"nomenclature": None})


def test_deletion__setter_type_error__reported_without_staging(monkeypatch):
    model = DishModel.create("Смесь", [], "Смешать")
    deletion = EntityDeletion(model)

    def fail_setter(self, value):
        raise TypeError("Недопустимый тип")

    monkeypatch.setattr(DishModel, "recipe", DishModel.recipe.setter(fail_setter))
    with pytest.raises(ValidationException) as error:
        deletion.set_field(model, "recipe", 123)

    assert isinstance(error.value.__cause__, TypeError)
    assert deletion.replacements == {}
