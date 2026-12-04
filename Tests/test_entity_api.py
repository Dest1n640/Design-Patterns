"""Интеграционные тесты CRUD через HTTP-интерфейс приложения ASGI."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from threading import Event
from unittest.mock import Mock
from urllib.parse import unquote

import pytest

from Src.Core.exception import PersistenceException
from Src.Core.named_model import NamedModel
from Src.Core.report_type import ReportType
from Src.Core.validation import Validation
from Src.Logics.Convertors.basic_serialize import BasicSerialize
from Src.Logics.deserialize_factory import DeserializeFactory
from Src.Logics.entity_service import EntityService
from Src.Logics.entity_type import EntityType
from Src.Logics.model_index import ModelIndex
from Src.Logics.settings_manager import SettingsManager
from Src.Logics.storage_manager import StorageManager
from Src.Models.dish_model import DishModel
from Src.Models.measurement_unit_model import MeasurementUnitModel
from Src.Models.settings_model import SettingsModel


def _asgi_response(
    app, method: str, path: str, data: object = None
) -> tuple[int, dict[bytes, bytes], bytes]:
    """Выполняет запрос через ASGI и возвращает статус, заголовки и байты ответа."""
    messages = []
    body = b"" if data is None else json.dumps(data).encode()
    path, _, query_string = path.partition("?")

    async def receive() -> dict:
        """Передаёт приложению тело запроса одним сообщением ASGI."""
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message: dict) -> None:
        """Собирает сообщения ответа приложения."""
        messages.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": query_string.encode(),
        "root_path": "",
        "headers": [(b"content-type", b"application/json")],
        "server": ("testserver", 80),
        "client": ("127.0.0.1", 1234),
    }
    asyncio.run(app(scope, receive, send))
    start = next(item for item in messages if item["type"] == "http.response.start")
    content = b"".join(
        item.get("body", b"")
        for item in messages
        if item["type"] == "http.response.body"
    )
    return start["status"], dict(start["headers"]), content


def _request(app, method: str, path: str, data: object = None) -> tuple[int, object]:
    """Выполняет запрос через ASGI и декодирует ответ JSON."""
    status, _, content = _asgi_response(app, method, path, data)
    return status, json.loads(content) if content else None


@pytest.fixture
def api(monkeypatch):
    """Подключает пустое хранилище и возвращает функцию запросов к приложению."""
    import main

    StorageManager._instance = None
    monkeypatch.setattr(main, "storage_manager", StorageManager())
    return partial(_request, main.app)


@pytest.fixture
def entity_payloads() -> dict[str, dict]:
    """Возвращает корректные запросы создания всех доменных моделей."""
    group = {"type": "NomenclatureGroupModel", "name": "Группа"}
    unit = {"type": "MeasurementUnitModel", "name": "грамм", "coefficient": 1}
    position = {
        "name": "Продукт",
        "full_name": "Полное название продукта",
        "group": group,
        "measurement_unit": unit,
        "position_type": "raw_material",
    }
    ingredient = position | {"type": "IngredientModel", "brutto": 10, "netto": 8}
    dish = {
        "type": "DishModel",
        "name": "Блюдо",
        "ingredients": [ingredient],
        "recipe": "Приготовить",
    }
    premises = {
        "type": "PremisesModel",
        "name": "Помещение",
        "address": "Адрес",
        "square": 10,
    }
    warehouse = {
        "name": "Склад",
        "premises": premises,
        "warehouse_owner": {"type": "RestaurantModel", "name": "Владелец"},
    }
    return {
        "measurement_units": unit,
        "nomenclature_groups": group,
        "nomenclature": position,
        "restaurants": {"name": "Ресторан"},
        "production_shops": {"name": "Цех"},
        "warehouses": warehouse,
        "stock_movements": {
            "nomenclature": position | {"type": "NomenclatureModel"},
            "warehouse": warehouse | {"type": "WarehouseModel"},
            "occurred_at": "2026-11-01T08:00:00",
            "quantity": 10,
        },
        "technological_maps": {"name": "Карта", "dishes": [dish]},
        "organizations": {
            "name": "Организация",
            "inn": "7701234567",
            "bic": "044525225",
            "curr_account": "40702810000000000001",
            "legal_form": "ООО",
        },
        "premises": premises,
        "dishes": dish,
        "ingredients": ingredient,
    }


@pytest.mark.parametrize("entity_type", [item.name.lower() for item in EntityType])
def test_entity_api__all_model_types__crud_lifecycle(api, entity_payloads, entity_type):
    """Каждая зарегистрированная модель поддерживает полный цикл CRUD через HTTP."""
    # Подготовка
    path = f"/entities/{entity_type}"
    payload = entity_payloads[entity_type]
    changes = (
        {"quantity": -11} if entity_type == "stock_movements" else {"name": "Новое имя"}
    )

    # Действия
    created_status, created = api("POST", path, payload)
    entity_path = f"{path}/{created['id']}"
    read_status, stored = api("GET", entity_path)
    updated_status, updated = api("PATCH", entity_path, changes)
    deleted_status, deleted = api("DELETE", entity_path)
    missing_status, _ = api("GET", entity_path)

    # Проверки
    assert created_status == 201
    assert read_status == 200
    assert stored == created
    assert updated_status == 200
    assert updated == created | changes
    assert deleted_status == 204
    assert deleted is None
    assert missing_status == 404


@pytest.mark.parametrize(
    ("entity_type", "field", "operator", "value"),
    [
        ("nomenclature", "group.name", "LIKE", "группа"),
        ("nomenclature_groups", "id", "EQUALS", "filter"),
        ("measurement_units", "base_unit.name", "EQUALS", "грамм"),
        ("technological_maps", "dishes.ingredients.name", "EQUALS", "Продукт"),
    ],
)
def test_entity_api__filter_collection__matching_models_returned(
    api, entity_payloads, entity_type, field, operator, value
):
    """POST выбирает DTO коллекции, а GET по коду filter доступен по тому же пути."""
    # Подготовка
    path = f"/entities/{entity_type}"
    source = entity_payloads[entity_type]
    payload = source | {"id": "filter"}
    if entity_type == "measurement_units":
        payload |= {"name": "килограмм", "coefficient": 1000, "base_unit": source}
    created_status, created = api("POST", path, payload)
    filters = {"filters": [{"field": field, "filter_type": operator, "value": value}]}

    # Действия
    status, result = api("POST", f"{path}/filter", filters)
    read_status, stored = api("GET", f"{path}/filter")

    # Проверки
    assert created_status == 201
    assert status == 200
    assert result == [created]
    assert read_status == 200
    assert stored == created


def test_entity_api__filter_field_for_another_model__validation_error(api):
    """Вложенное поле проверяется DTO той коллекции, которая указана в маршруте."""
    # Подготовка
    payload = {
        "filters": [
            {"field": "base_unit.name", "filter_type": "EQUALS", "value": "грамм"}
        ]
    }

    # Действия
    status, response = api("POST", "/entities/nomenclature_groups/filter", payload)
    unsupported_status, _ = api("POST", "/entities/warehouses/filter", {"filters": []})

    # Проверки
    assert status == 422
    assert response["detail"][0]["loc"] == ["body", "filters", 0, "field"]
    assert unsupported_status == 404


def test_entity_api__get_filter_fields__advertised_field_is_filterable(api):
    """GET раскрывает вложенную связь, а POST принимает возвращённое поле."""
    # Подготовка
    metadata_path = "/filter-fields/measurement_units"
    collection_path = "/entities/measurement_units"
    kilogram = {
        "name": "килограмм",
        "coefficient": 1000,
        "base_unit": {
            "name": "грамм",
            "coefficient": 1,
            "type": "MeasurementUnitModel",
        },
    }

    # Действия
    root_status, root = api("GET", metadata_path)
    nested_status, nested = api("GET", f"{metadata_path}?path={root['nested'][0]}")
    created_status, created = api("POST", collection_path, kilogram)
    filter_status, result = api(
        "POST",
        f"{collection_path}/filter",
        {
            "filters": [
                {
                    "field": nested["fields"][1],
                    "filter_type": nested["operators"][0],
                    "value": "грамм",
                }
            ]
        },
    )
    invalid_status, _ = api("GET", f"{metadata_path}?path=coefficient")
    unsupported_status, _ = api("GET", "/filter-fields/warehouses")

    # Проверки
    assert root_status == nested_status == filter_status == 200
    assert root == {
        "fields": ["id", "name"],
        "nested": ["base_unit"],
        "operators": ["EQUALS", "LIKE"],
    }
    assert nested == {
        "fields": ["base_unit.id", "base_unit.name"],
        "nested": ["base_unit.base_unit"],
        "operators": ["EQUALS", "LIKE"],
    }
    assert created_status == 201
    assert result == [created]
    assert invalid_status == 422
    assert unsupported_status == 404


def test_entity_api__filter_renamed_property__uses_current_model(
    api, entity_payloads, monkeypatch
):
    """Путь фильтра соответствует новому имени свойства в доменной модели."""
    # Подготовка
    path = "/entities/technological_maps"
    created_status, created = api("POST", path, entity_payloads["technological_maps"])
    monkeypatch.setattr(DishModel, "components", DishModel.ingredients, raising=False)
    monkeypatch.delattr(DishModel, "ingredients")
    condition = {"filter_type": "EQUALS", "value": "Продукт"}

    # Действия
    status, matches = api(
        "POST",
        f"{path}/filter",
        {"filters": [condition | {"field": "dishes.components.name"}]},
    )
    old_status, _ = api(
        "POST",
        f"{path}/filter",
        {"filters": [condition | {"field": "dishes.ingredients.name"}]},
    )
    metadata_status, metadata = api(
        "GET", "/filter-fields/technological_maps?path=dishes"
    )

    # Проверки
    assert created_status == 201
    assert status == 200
    assert [item["id"] for item in matches] == [created["id"]]
    assert old_status == 422
    assert metadata_status == 200
    assert metadata["nested"] == ["dishes.components", "dishes.nomenclature"]


def test_entity_api__turnover_balance__filtered_period_calculated(api, entity_payloads):
    """ОСВ считает обороты по складам и отделяет их от начального остатка."""
    # Подготовка
    storage = StorageManager()
    storage.start(SettingsModel())
    source = entity_payloads["stock_movements"]
    movement_path = "/entities/stock_movements"
    report_path = "/reports/turnover-balance"
    status, opening = api("POST", movement_path, source)
    assert status == 201
    references = {name: opening[name] for name in ("warehouse", "nomenclature")}
    for day, quantity in [(2, 5.5), (3, -3.2), (4, 20)]:
        status, _ = api(
            "POST",
            movement_path,
            references
            | {"occurred_at": f"2026-11-0{day}T08:00:00", "quantity": quantity},
        )
        assert status == 201
    other_status, other = api(
        "POST",
        movement_path,
        source
        | {
            "warehouse": source["warehouse"] | {"name": "Резервный склад"},
            "nomenclature": opening["nomenclature"],
            "occurred_at": "2026-11-02T08:00:00",
            "quantity": 2,
        },
    )
    assert other_status == 201
    storage.read()
    payload = {
        "start_date": "2026-11-02",
        "end_date": "2026-11-03",
        "filters": [
            {"field": "group.name", "filter_type": "EQUALS", "value": "Группа"}
        ],
    }

    # Действия
    report_status, report = api("POST", report_path, payload)
    empty_status, empty = api(
        "POST",
        report_path,
        {"filters": [{"field": "id", "filter_type": "EQUALS", "value": "missing"}]},
    )
    invalid_status, _ = api("POST", report_path, payload | {"end_date": "2026-11-01"})
    invalid_filter_status, invalid_filter = api(
        "POST",
        report_path,
        {"filters": [{"field": "quantity", "filter_type": "EQUALS", "value": "10"}]},
    )

    # Проверки
    assert report_status == empty_status == 200
    assert empty == []
    assert invalid_status == invalid_filter_status == 422
    assert invalid_filter["detail"][0]["loc"] == ["body", "filters", 0, "field"]
    totals = {
        row["warehouse_id"]: (
            row["opening_balance"],
            row["receipts"],
            row["issues"],
            row["closing_balance"],
        )
        for row in report
    }
    assert totals == {
        opening["warehouse"]["id"]: ("10", "5.5", "3.2", "12.3"),
        other["warehouse"]["id"]: ("0", "2", "0", "2"),
    }
    assert {row["nomenclature_id"] for row in report} == {opening["nomenclature"]["id"]}


@pytest.mark.parametrize("persistent", [False, True])
def test_entity_api__incremental_crud__full_index_scan_unused(
    api, monkeypatch, tmp_path, persistent
):
    """CRUD изменяет счётчики без чтения всех моделей и пересоздания индекса."""
    # Подготовка
    storage = StorageManager()
    if persistent:
        storage.start(SettingsModel(), str(tmp_path / "storage.json"))
    blocked = Mock(side_effect=AssertionError("Полный обход индекса при CRUD"))
    monkeypatch.setattr(StorageManager, "get_all_models", blocked)
    monkeypatch.setattr(StorageManager, "_build_indexes", blocked)
    monkeypatch.setattr(ModelIndex, "register", blocked)

    # Действия
    created_status, gram = api(
        "POST", "/entities/measurement_units", {"name": "грамм", "coefficient": 1}
    )
    owner_status, kilogram = api(
        "POST",
        "/entities/measurement_units",
        {"name": "килограмм", "coefficient": 1000, "base_unit": gram},
    )
    renamed_status, _ = api(
        "PATCH", f"/entities/measurement_units/{kilogram['id']}", {"id": "renamed"}
    )
    protected_status, _ = api("DELETE", f"/entities/measurement_units/{gram['id']}")
    changed_status, updated = api(
        "PATCH",
        "/entities/measurement_units/renamed",
        {
            "base_unit": {
                "type": "MeasurementUnitModel",
                "id": "new-gram",
                "name": "Новая базовая единица",
                "coefficient": 1,
            }
        },
    )
    released_count = storage.get_reference_count(gram["id"])
    new_count = storage.get_reference_count("new-gram")
    deleted_gram_status, _ = api("DELETE", f"/entities/measurement_units/{gram['id']}")
    deleted_owner_status, _ = api("DELETE", "/entities/measurement_units/renamed")
    remaining_count = storage.get_reference_count("new-gram")
    deleted_new_status, _ = api("DELETE", "/entities/measurement_units/new-gram")

    # Проверки
    assert (created_status, owner_status) == (201, 201)
    assert (renamed_status, protected_status, changed_status) == (200, 409, 200)
    assert updated["base_unit"]["id"] == "new-gram"
    assert (released_count, new_count, remaining_count) == (0, 1, 0)
    assert (deleted_gram_status, deleted_owner_status, deleted_new_status) == (
        204,
        204,
        204,
    )
    assert storage.measurement_units == []
    blocked.assert_not_called()


def test_entity_api__renamed_root_reuses_old_id__cross_collection_links_restored(
    api, entity_payloads, tmp_path
):
    """Смена кода сохраняет вложенную модель другого типа со старым кодом корня."""
    # Подготовка
    storage = StorageManager()
    file_name = tmp_path / "storage.json"
    storage.start(SettingsModel(), str(file_name))
    _, warehouse = api("POST", "/entities/warehouses", entity_payloads["warehouses"])
    old_id = warehouse["id"]
    previous_premises_id = warehouse["premises"]["id"]
    changes = {
        "id": "renamed-warehouse",
        "premises": entity_payloads["premises"] | {"id": old_id},
    }

    # Действия
    status, updated = api("PATCH", f"/entities/warehouses/{old_id}", changes)
    missing_status, _ = api("GET", f"/entities/warehouses/{old_id}")
    StorageManager._instance = None
    restored = StorageManager()
    restored.start(SettingsModel(), str(file_name))
    loaded = restored.get_entity("warehouses", "renamed-warehouse")
    premises = restored.get_entity("premises", old_id)

    # Проверки
    assert status == 200
    assert missing_status == 404
    assert updated["premises"]["id"] == old_id
    assert loaded.premises is premises
    assert restored.get_reference_count(old_id) == 1
    assert restored.get_reference_count(previous_premises_id) == 0
    assert restored.get_reference_count(loaded.id) == 0


def test_entity_api__shared_reference__patch_updates_all_owners(api, entity_payloads):
    """Изменение связанной модели отражается у всех владельцев общей ссылки."""
    # Подготовка
    _, group = api("POST", "/entities/nomenclature_groups", {"name": "Группа"})
    _, unit = api(
        "POST", "/entities/measurement_units", {"name": "грамм", "coefficient": 1}
    )
    payload = entity_payloads["nomenclature"] | {
        "group": group,
        "measurement_unit": unit,
    }
    _, first = api("POST", "/entities/nomenclature", payload)
    _, second = api("POST", "/entities/nomenclature", payload)
    storage = StorageManager()
    original = storage.get_entity("nomenclature_groups", group["id"])

    # Действия
    status, _ = api(
        "PATCH",
        f"/entities/nomenclature_groups/{group['id']}",
        {"name": "Общая группа"},
    )
    _, first_loaded = api("GET", f"/entities/nomenclature/{first['id']}")
    _, second_loaded = api("GET", f"/entities/nomenclature/{second['id']}")

    # Проверки
    assert status == 200
    assert first_loaded["group"]["name"] == "Общая группа"
    assert second_loaded["group"]["name"] == "Общая группа"
    assert storage.get_entity("nomenclature", first["id"]).group is original
    assert storage.get_entity("nomenclature", second["id"]).group is original


def test_entity_api__conflicting_nested_object__request_rejected(api, entity_payloads):
    """Новый запрос не может изменить сохранённый объект через вложенное описание."""
    # Подготовка
    _, group = api("POST", "/entities/nomenclature_groups", {"name": "Группа"})
    payload = entity_payloads["nomenclature"] | {"group": group | {"name": "Конфликт"}}

    # Действия
    status, error = api("POST", "/entities/nomenclature", payload)
    _, groups = api("GET", "/entities/nomenclature_groups")
    _, positions = api("GET", "/entities/nomenclature")

    # Проверки
    assert status == 409
    assert error["field"] == "id"
    assert groups == [group]
    assert positions == []


def test_entity_api__invalid_nested_creation__no_partial_changes(api, entity_payloads):
    """Ошибка вложенной модели отклоняет создание всей совокупности объектов."""
    # Подготовка
    payload = entity_payloads["nomenclature"]
    payload["measurement_unit"]["coefficient"] = 0

    # Действия
    status, _ = api("POST", "/entities/nomenclature", payload)

    # Проверки
    assert status == 422
    assert StorageManager().nomenclature == []
    assert StorageManager().nomenclature_groups == []
    assert StorageManager().measurement_units == []


def test_entity_api__extra_creation_fields__ignored(api, entity_payloads):
    """Создание использует поля конструктора и игнорирует дополнительные данные."""
    # Подготовка
    payload = entity_payloads["nomenclature"] | {
        "unused": {"type": "RestaurantModel", "name": "Лишний объект"}
    }
    payload["measurement_unit"].update({"base_coefficient": 2, "unused": True})

    # Действия
    status, created = api("POST", "/entities/nomenclature", payload)

    # Проверки
    assert status == 201
    assert "unused" not in created
    assert "unused" not in created["measurement_unit"]
    assert created["measurement_unit"]["base_coefficient"] == 1
    assert StorageManager().restaurants == []


def test_entity_api__invalid_patch__original_and_nested_objects_kept(
    api, entity_payloads
):
    """Ошибка PATCH сохраняет исходное состояние и не добавляет вложенные объекты."""
    # Подготовка
    _, warehouse = api("POST", "/entities/warehouses", entity_payloads["warehouses"])
    path = f"/entities/warehouses/{warehouse['id']}"
    changes = {
        "name": "Новое имя",
        "premises": entity_payloads["premises"] | {"name": "Новое помещение"},
        "warehouse_owner": {"type": "RestaurantModel", "name": ""},
    }

    # Действия
    status, _ = api("PATCH", path, changes)
    _, stored = api("GET", path)
    _, premises = api("GET", "/entities/premises")

    # Проверки
    assert status == 422
    assert stored == warehouse
    assert premises == [warehouse["premises"]]


def test_entity_api__patch_lists__replace_links_and_keep_nested_models(
    api, entity_payloads
):
    """PATCH заменяет список целиком и сохраняет исключённые объекты в коллекциях."""
    # Подготовка
    _, recipe = api(
        "POST", "/entities/technological_maps", entity_payloads["technological_maps"]
    )
    dish = recipe["dishes"][0]
    dish_path = f"/entities/dishes/{dish['id']}"

    # Действия
    blocked_status, _ = api("DELETE", dish_path)
    status, updated = api(
        "PATCH", f"/entities/technological_maps/{recipe['id']}", {"dishes": []}
    )
    retained_status, retained = api("GET", dish_path)
    deleted_status, _ = api("DELETE", dish_path)
    ingredient_status, _ = api(
        "GET", f"/entities/ingredients/{dish['ingredients'][0]['id']}"
    )

    # Проверки
    assert blocked_status == 409
    assert status == 200
    assert updated["dishes"] == []
    assert retained_status == 200
    assert retained == dish
    assert deleted_status == 204
    assert ingredient_status == 200


@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_entity_api__incoming_reference__delete_and_id_change_blocked(api, method):
    """Входящая ссылка запрещает удаление сущности и смену её идентификатора."""
    # Подготовка
    _, gram = api(
        "POST", "/entities/measurement_units", {"name": "грамм", "coefficient": 1}
    )
    _, kilogram = api(
        "POST",
        "/entities/measurement_units",
        {"name": "килограмм", "coefficient": 1000, "base_unit": gram},
    )
    path = f"/entities/measurement_units/{gram['id']}"

    # Действия
    status, _ = api(method, path, {"id": "new-code"})
    _, stored = api("GET", path)
    _, owner = api("GET", f"/entities/measurement_units/{kilogram['id']}")

    # Проверки
    assert status == 409
    assert stored == gram
    assert owner == kilogram


@pytest.mark.parametrize("new_id", ["new-code", "section/new-code"])
def test_entity_api__unreferenced_id_change__new_code_available(api, new_id):
    """Сущность без входящих ссылок доступна по новому коду после PATCH."""
    # Подготовка
    _, group = api("POST", "/entities/nomenclature_groups", {"name": "Группа"})
    old_path = f"/entities/nomenclature_groups/{group['id']}"

    # Действия
    status, updated = api("PATCH", old_path, {"id": new_id})
    old_status, _ = api("GET", old_path)
    new_status, stored = api("GET", f"/entities/nomenclature_groups/{new_id}")

    # Проверки
    assert status == 200
    assert updated["id"] == new_id
    assert old_status == 404
    assert new_status == 200
    assert stored == updated


def test_entity_api__id_collision_on_patch__both_entities_kept(api):
    """Смена кода на занятый отклоняется даже при совпадающих данных моделей."""
    # Подготовка
    payload = {"name": "Группа"}
    _, first = api("POST", "/entities/nomenclature_groups", payload)
    _, second = api("POST", "/entities/nomenclature_groups", payload)

    # Действия
    status, _ = api(
        "PATCH", f"/entities/nomenclature_groups/{first['id']}", {"id": second["id"]}
    )
    _, stored = api("GET", "/entities/nomenclature_groups")

    # Проверки
    assert status == 409
    assert stored == [first, second]


def test_entity_api__cyclic_reference_on_patch__original_graph_kept(api):
    """PATCH отклоняет циклическую зависимость единиц измерения до её применения."""
    # Подготовка
    _, gram = api(
        "POST", "/entities/measurement_units", {"name": "грамм", "coefficient": 1}
    )
    _, kilogram = api(
        "POST",
        "/entities/measurement_units",
        {"name": "килограмм", "coefficient": 1000, "base_unit": gram},
    )
    path = f"/entities/measurement_units/{gram['id']}"

    # Действия
    status, _ = api("PATCH", path, {"base_unit": kilogram})
    _, stored = api("GET", path)

    # Проверки
    assert status == 409
    assert stored == gram


@pytest.mark.parametrize("changes", [{"unknown": 1}, {"base_coefficient": 1}])
def test_entity_api__invalid_patch_fields__validation_error(api, changes):
    """PATCH отклоняет неизвестные и вычисляемые поля без изменения объекта."""
    # Подготовка
    _, unit = api(
        "POST", "/entities/measurement_units", {"name": "грамм", "coefficient": 1}
    )
    path = f"/entities/measurement_units/{unit['id']}"

    # Действия
    status, _ = api("PATCH", path, changes)
    _, stored = api("GET", path)

    # Проверки
    assert status == 422
    assert stored == unit


@pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE"])
def test_entity_api__unknown_collection__not_found(api, method):
    """Операции записи возвращают HTTP 404 для неизвестной коллекции."""
    # Подготовка
    path = "/entities/missing"
    if method != "POST":
        path += "/missing-id"

    # Действия
    status, _ = api(method, path, {"name": "Объект"})

    # Проверки
    assert status == 404


@pytest.mark.parametrize(
    "payload",
    [
        [],
        "text",
        None,
        {"name": ""},
        {"name": "Группа", "id": 42},
        {"name": "Группа", "type": "RestaurantModel"},
    ],
)
def test_entity_api__invalid_creation__validation_error(api, payload):
    """Некорректное тело запроса или поля модели отклоняются на границе HTTP."""
    # Подготовка
    # Данные предоставлены параметризацией.

    # Действия
    status, _ = api("POST", "/entities/nomenclature_groups", payload)

    # Проверки
    assert status == 422
    assert StorageManager().nomenclature_groups == []


def test_entity_api__cross_field_patch__whole_model_validated(api):
    """PATCH проверяет зависимость коэффициента от базовой единицы измерения."""
    # Подготовка
    _, gram = api(
        "POST", "/entities/measurement_units", {"name": "грамм", "coefficient": 1}
    )
    _, kilogram = api(
        "POST",
        "/entities/measurement_units",
        {"name": "килограмм", "coefficient": 1000, "base_unit": gram},
    )

    # Действия
    invalid_status, _ = api(
        "PATCH", f"/entities/measurement_units/{gram['id']}", {"coefficient": 2}
    )
    valid_status, updated = api(
        "PATCH", f"/entities/measurement_units/{kilogram['id']}", {"coefficient": 2000}
    )

    # Проверки
    assert invalid_status == 422
    assert valid_status == 200
    assert updated["coefficient"] == updated["base_coefficient"] == 2000


def test_entity_api__linked_coefficient_overflow__patch_rolled_back(api, tmp_path):
    """Переполнение коэффициента зависимой единицы откатывает PATCH."""
    # Подготовка
    file_name = tmp_path / "storage.json"
    StorageManager().start(SettingsModel(), str(file_name))
    path = "/entities/measurement_units"
    _, base = api("POST", path, {"name": "Базовая", "coefficient": 1})
    _, middle = api(
        "POST", path, {"name": "Промежуточная", "coefficient": 1e150, "base_unit": base}
    )
    _, dependent = api(
        "POST", path, {"name": "Зависимая", "coefficient": 1e150, "base_unit": middle}
    )
    original_file = file_name.read_bytes()

    # Действия
    status, _ = api("PATCH", f"{path}/{middle['id']}", {"coefficient": 1e170})
    read_status, current = api("GET", f"{path}/{dependent['id']}")

    # Проверки
    assert status == 503
    assert file_name.read_bytes() == original_file
    assert read_status == 200
    assert current == dependent


@pytest.mark.parametrize(
    ("entity_type", "field"),
    [
        ("measurement_units", "coefficient"),
        ("nomenclature", "position_type"),
        ("ingredients", "brutto"),
        ("dishes", "ingredients"),
        ("warehouses", "warehouse_owner"),
        ("premises", "square"),
        ("organizations", "inn"),
    ],
)
def test_entity_api__required_field_missing__no_models_created(
    api, entity_payloads, entity_type, field
):
    """Создание через сеттеры сохраняет проверки обязательных полей всех моделей."""
    # Подготовка
    payload = entity_payloads[entity_type].copy()
    del payload[field]

    # Действия
    status, error = api("POST", f"/entities/{entity_type}", payload)

    # Проверки
    assert status == 422
    assert error["field"] == field
    assert StorageManager().get_all_models() == []


def test_entity_api__concurrent_same_id__one_creation_succeeds(api):
    """Параллельные запросы не создают две сущности с одинаковым кодом."""
    # Подготовка
    request = partial(
        api, "POST", "/entities/nomenclature_groups", {"id": "same", "name": "Группа"}
    )

    # Действия
    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(lambda _: request(), range(2)))

    # Проверки
    assert sorted(status for status, _ in responses) == [201, 409]
    assert len(StorageManager().nomenclature_groups) == 1


def test_entity_api__new_enum_member__persistent_crud_supported(
    api, monkeypatch, register_entity_type, tmp_path
):
    """Одна запись перечисления подключает модель к HTTP-методам и сохранению."""

    # Подготовка
    import main

    class TagModel(NamedModel):
        """Дополнительная модель для проверки расширяемости CRUD."""

        def __init__(self) -> None:
            """Создаёт пустую метку с выключенным признаком активности."""
            super().__init__()
            self.__enabled = False

        @property
        def enabled(self) -> bool:
            """Возвращает признак активности метки."""
            return self.__enabled

        @enabled.setter
        def enabled(self, new_enabled: bool) -> None:
            """Проверяет и устанавливает признак активности метки."""
            self.__enabled = Validation.validate_instance(
                new_enabled, bool, "enabled", "Ожидается логическое значение"
            )

    register_entity_type("tags", TagModel)
    StorageManager._instance = None
    storage = StorageManager()
    file_name = tmp_path / "tags.json"
    storage.start(SettingsModel(), str(file_name))
    monkeypatch.setattr(main, "storage_manager", storage)

    # Действия
    created_status, created = api(
        "POST", "/entities/tags", {"name": "Метка", "enabled": True}
    )
    path = f"/entities/tags/{created['id']}"
    updated_status, updated = api(
        "PATCH", path, {"name": "Новая метка", "enabled": False}
    )
    StorageManager._instance = None
    restored = StorageManager()
    restored.start(SettingsModel(), str(file_name))
    monkeypatch.setattr(main, "storage_manager", restored)
    read_status, loaded = api("GET", path)
    deleted_status, _ = api("DELETE", path)

    # Проверки
    assert created_status == 201
    assert created["type"] == "TagModel"
    assert created["enabled"] is True
    assert updated_status == 200
    assert updated["name"] == "Новая метка"
    assert updated["enabled"] is False
    assert read_status == 200
    assert loaded == updated
    assert deleted_status == 204


@pytest.mark.parametrize(
    "values",
    [
        ["one", 2, 1.5, True, {"nested": [False, 0]}],
        {"label": "one", "count": 2, "enabled": True, "empty": None},
    ],
)
def test_entity_api__scalar_collection__values_preserved_after_restart(
    api, monkeypatch, link_model_type, tmp_path, values
):
    """Списки и словари простых значений проходят CRUD и перезапуск."""
    # Подготовка
    import main

    StorageManager._instance = None
    storage = StorageManager()
    file_name = tmp_path / "links.json"
    storage.start(SettingsModel(), str(file_name))
    monkeypatch.setattr(main, "storage_manager", storage)

    # Действия
    status, created = api(
        "POST", "/entities/links", {"id": "fields", "name": "Поля", "links": values}
    )
    StorageManager._instance = None
    restored = StorageManager()
    restored.start(SettingsModel(), str(file_name))
    monkeypatch.setattr(main, "storage_manager", restored)
    read_status, loaded = api("GET", "/entities/links/fields")

    # Проверки
    assert status == 201
    assert created["links"] == values
    assert read_status == 200
    assert loaded == created


@pytest.mark.parametrize("entity_id", ["simple", "единица-1", "section/code"])
@pytest.mark.parametrize("format_prefix", ["csv/", ""])
def test_entity_api__report_id__csv_download_available(
    api, monkeypatch, entity_id, format_prefix
):
    """Отчёты по кодам из CRUD скачиваются с корректным именем файла."""
    # Подготовка
    import main

    monkeypatch.setattr(
        main.settings_manager.settings, "response_format", ReportType.CSV
    )
    created_status, _ = api(
        "POST",
        "/entities/measurement_units",
        {"id": entity_id, "name": "Единица", "coefficient": 1},
    )

    # Действия
    status, headers, content = _asgi_response(
        main.app, "GET", f"/reports/{format_prefix}measurement_unit/{entity_id}"
    )

    # Проверки
    assert created_status == 201
    assert status == 200
    assert headers[b"content-type"] == b"application/octet-stream"
    expected_name = f"measurement_unit_{entity_id}.csv"
    disposition = headers[b"content-disposition"].decode("ascii")
    if entity_id == "simple":
        assert disposition == f'attachment; filename="{expected_name}"'
    else:
        prefix = "attachment; filename*=UTF-8''"
        assert disposition.startswith(prefix)
        assert unquote(disposition.removeprefix(prefix)) == expected_name
    assert "Единица" in content.decode("utf-8-sig")


@pytest.mark.parametrize(
    ("path", "expected_status"),
    [("/reports/unknown/code", 404), ("/reports/unknown/measurement_unit/code", 422)],
)
def test_entity_api__unknown_report_route_value__status_preserved(
    api, path, expected_status
):
    """Маршруты отчётов сохраняют статусы неизвестного формата и типа сущности."""
    # Подготовка: маршрут и статус переданы параметризацией.

    # Действия
    status, _ = api("GET", path)

    # Проверки
    assert status == expected_status


def test_entity_api__active_organization__settings_reference_preserved(api):
    """PATCH обновляет организацию в настройках, а её удаление блокируется."""
    # Подготовка
    settings = SettingsManager()
    settings.read()
    storage = StorageManager()
    storage.start(settings.settings)
    organization = settings.settings.organization
    path = f"/entities/organizations/{organization.id}"

    # Действия
    updated_status, _ = api("PATCH", path, {"name": "Новое название"})
    deleted_status, _ = api("DELETE", path)

    # Проверки
    assert updated_status == 200
    assert settings.settings.organization is organization
    assert organization.name == "Новое название"
    assert deleted_status == 409
    assert storage.get_entity("organizations", organization.id) is organization


@pytest.mark.parametrize("collection_response", [False, True])
def test_entity_api__concurrent_get_and_patch__consistent_response(
    api, monkeypatch, collection_response
):
    """GET формирует целостный снимок до применения параллельного PATCH."""
    # Подготовка
    _, gram = api(
        "POST", "/entities/measurement_units", {"name": "грамм", "coefficient": 1}
    )
    _, unit = api(
        "POST",
        "/entities/measurement_units",
        {
            "name": "единица",
            "coefficient": 1000,
            "base_unit": gram,
        },
    )
    storage = StorageManager()
    original = storage.get_entity("measurement_units", unit["id"])
    captured = Event()
    resume = Event()
    writer_started = Event()
    writer_finished = Event()
    original_convert = BasicSerialize.convert
    path = "/entities/measurement_units"
    if not collection_response:
        path += f"/{unit['id']}"

    def paused_convert(self, source):
        """Останавливает сериализацию между чтением простых полей и ссылок."""
        result = original_convert(self, source)
        if source is original and not captured.is_set():
            captured.set()
            if not resume.wait(5):
                raise RuntimeError("Сериализация не получила сигнал продолжения")
        return result

    def update_unit():
        """Изменяет единицу измерения из параллельного потока."""
        writer_started.set()
        replacement = MeasurementUnitModel.create("единица", 1)
        replacement.id = unit["id"]
        EntityService(storage).update("measurement_units", unit["id"], replacement)
        writer_finished.set()

    monkeypatch.setattr(BasicSerialize, "convert", paused_convert)

    # Действия
    with ThreadPoolExecutor(max_workers=2) as executor:
        reader = executor.submit(api, "GET", path)
        try:
            assert captured.wait(5)
            writer = executor.submit(update_unit)
            assert writer_started.wait(5)
            finished_during_read = writer_finished.wait(0.1)
        finally:
            resume.set()
        status, response = reader.result(timeout=5)
        writer.result(timeout=5)
    restored = DeserializeFactory().convert(response)

    # Проверки
    assert status == 200
    assert not finished_during_read
    if collection_response:
        assert response == [gram, unit]
        assert restored[1].coefficient == 1000
    else:
        assert response == unit
        assert restored.coefficient == 1000
    assert original.coefficient == 1
    assert original.base_unit is None


def test_entity_api__autosave_restart__created_entity_available(
    api, tmp_path, monkeypatch
):
    """Созданная через HTTP сущность доступна после восстановления приложения."""
    # Подготовка
    import main

    file_name = tmp_path / "storage.json"
    StorageManager().start(SettingsModel(), str(file_name))

    # Действия
    created_status, created = api(
        "POST", "/entities/nomenclature_groups", {"name": "Сохранённая"}
    )
    StorageManager._instance = None
    restored = StorageManager()
    settings = SettingsModel()
    settings.first_start = True
    restored.start(settings, str(file_name))
    monkeypatch.setattr(main, "storage_manager", restored)
    read_status, loaded = api("GET", f"/entities/nomenclature_groups/{created['id']}")

    # Проверки
    assert created_status == 201
    assert read_status == 200
    assert loaded == created


@pytest.mark.parametrize("stage", ["replace", "open", "cleanup"])
def test_entity_api__save_failure__service_error_and_retry(
    api, tmp_path, monkeypatch, stage
):
    """Ошибка сохранения возвращает HTTP 503, после восстановления запись доступна."""
    # Подготовка
    file_name = tmp_path / "storage.json"
    storage = StorageManager()
    storage.start(SettingsModel(), str(file_name))
    original_file = file_name.read_bytes()

    # Действия
    with monkeypatch.context() as patch:
        operation = "Path.open" if stage == "open" else "os.replace"
        patch.setattr(
            f"Src.Logics.storage_manager.{operation}",
            Mock(side_effect=PermissionError("Запись недоступна")),
        )
        if stage == "cleanup":
            patch.setattr(
                "Src.Logics.storage_manager.Path.unlink",
                Mock(side_effect=PermissionError("Очистка недоступна")),
            )
        failed_status, error = api(
            "POST", "/entities/nomenclature_groups", {"name": "Ошибка"}
        )
    failed_file = file_name.read_bytes()
    failed_models = storage.nomenclature_groups
    retry_status, created = api(
        "POST", "/entities/nomenclature_groups", {"name": "Сохранённая"}
    )
    saved = json.loads(file_name.read_text(encoding="utf-8"))

    # Проверки
    assert failed_status == 503
    assert "detail" in error
    assert failed_file == original_file
    assert failed_models == []
    assert retry_status == 201
    assert saved["nomenclature_groups"] == [created]


def test_entity_api__failed_save__only_http_failure_logged(api, journal, monkeypatch):
    storage = StorageManager()
    monkeypatch.setattr(
        storage,
        "apply_changes",
        Mock(side_effect=PersistenceException("Ошибка записи")),
    )
    path = "/entities/nomenclature_groups"
    assert api("POST", path, {"name": "Группа"})[0] == 503
    assert [(e["event_type"], e["details"]) for e in journal()] == [
        ("web_method_called", {"method": "POST", "path": path, "status": 503})
    ]


def test_entity_api__unhandled_exception__http_500_logged(api, journal, monkeypatch):
    monkeypatch.setattr(
        StorageManager(), "get_entity_types", Mock(side_effect=RuntimeError("Ошибка"))
    )
    with pytest.raises(RuntimeError, match="Ошибка"):
        api("GET", "/entities?name=example")
    assert [e["details"] for e in journal()] == [
        {"method": "GET", "path": "/entities", "status": 500}
    ]


def test_entity_api__stock_operations__events_written(api, entity_payloads, journal):
    """Движения, чтения и HTTP-статусы попадают в журнал через наблюдателя."""
    path = "/entities/stock_movements"
    item = f"{path}/movement"
    payload = entity_payloads["stock_movements"] | {"id": "movement"}
    expected_web = []
    for method, url, body, status in [
        ("POST", path, payload, 201),
        ("GET", path, None, 200),
        ("GET", item, None, 200),
        ("PATCH", item, {"quantity": -4}, 200),
        ("PATCH", item, {"quantity": 0}, 422),
        ("DELETE", item, None, 204),
        ("GET", item, None, 404),
    ]:
        assert api(method, url, body)[0] == status
        expected_web.append({"method": method, "path": url, "status": status})
    records = journal()

    web = [e["details"] for e in records if e["event_type"] == "web_method_called"]
    assert web == expected_web
    stock = [
        e["details"] for e in records if e["event_type"] == "stock_movement_changed"
    ]
    assert [(e["operation"], e["quantity"]) for e in stock] == [
        ("entity_created", 10),
        ("entity_updated", -4),
        ("entity_deleted", -4),
    ]
    assert all(e["warehouse_id"] and e["nomenclature_id"] for e in stock)
    crud = [
        e["event_type"] for e in records if e["details"].get("entity_id") == "movement"
    ]
    assert {"entity_created", "entity_read", "entity_updated", "entity_deleted"} <= set(
        crud
    )
    assert any(
        e["details"] == {"entity_type": "stock_movements", "count": 1} for e in records
    )


def test_entity_api__delete_position__legacy_recipe_requires_unambiguous_link(
    api, entity_payloads, journal, tmp_path
):
    """При совпадении реквизитов точную позицию для строки можно указать через API."""
    # Подготовка
    source = entity_payloads["nomenclature"]
    _, first = api("POST", "/entities/nomenclature", source)
    _, second = api("POST", "/entities/nomenclature", first | {"id": "another"})
    ingredient = first | {
        "id": "row",
        "type": "IngredientModel",
        "brutto": 2,
        "netto": 1,
    }
    payload = {
        "name": "Карта",
        "dishes": [
            {
                "type": "DishModel",
                "name": "Блюдо",
                "recipe": "Смешать",
                "ingredients": [
                    ingredient,
                    ingredient | {"id": "other", "nomenclature": second},
                ],
            }
        ],
    }
    assert api("POST", "/entities/technological_maps", payload)[0] == 201
    path = f"/entities/nomenclature/{first['id']}"

    # Действия
    assert "nomenclature" not in api("GET", "/entities/ingredients/row")[1]
    assert api("GET", "/entities/ingredients/other")[1]["nomenclature"] == second
    storage = StorageManager()
    snapshot = str(tmp_path / "recipes.json")
    storage.save(snapshot)
    storage.read(snapshot)
    conflict, _ = api("DELETE", path)
    before = api("GET", "/entities/technological_maps")[1]
    status, _ = api("PATCH", "/entities/ingredients/row", {"nomenclature": first})
    deleted, _ = api("DELETE", path)
    after = api("GET", "/entities/technological_maps")[1]

    # Проверки
    assert conflict == 409 and before[0]["dishes"][0]["ingredients"][0]["id"] == "row"
    assert status == 200 and deleted == 204
    assert [i["id"] for i in after[0]["dishes"][0]["ingredients"]] == ["other"]
    assert api("GET", f"/entities/nomenclature/{second['id']}")[0] == 200
    assert [
        e["details"]["removed_count"]
        for e in journal()
        if e["event_type"] == "recipe_cleaned"
    ] == [1]


def test_entity_api__detached_ingredients__survive_position_deletion(
    api, entity_payloads, tmp_path
):
    payload = entity_payloads["ingredients"]
    _, detached = api("POST", "/entities/ingredients", payload | {"nomenclature": None})
    position = {
        key: value
        for key, value in detached.items()
        if key not in {"id", "type", "nomenclature", "netto", "brutto"}
    }
    _, position = api("POST", "/entities/nomenclature", position)
    dish = entity_payloads["dishes"] | {
        "ingredients": [detached, detached | {"id": "linked", "nomenclature": position}]
    }
    status, created = api("POST", "/entities/dishes", dish)
    assert status == 201
    path = "/entities/ingredients/linked"
    status, updated = api("PATCH", path, {"nomenclature": None})
    assert status == 200 and updated["nomenclature"] is None

    storage = StorageManager()
    snapshot = str(tmp_path / "recipes.json")
    storage.save(snapshot)
    storage.read(snapshot)
    assert api("GET", path)[1]["nomenclature"] is None
    assert api("DELETE", f"/entities/nomenclature/{position['id']}")[0] == 204
    remaining = api("GET", f"/entities/dishes/{created['id']}")[1]["ingredients"]
    assert remaining == [detached, updated]
