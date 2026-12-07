"""Юнит-тесты для Src.Models.dish_model.DishModel."""

import pytest

from Src.Core.exception import ValidationException
from Src.Models.dish_model import DishModel
from Src.Models.ingredient_model import IngredientModel


def _build_ingredients(groups, units):
    """Возвращает валидный состав блюда из рецепта теста."""
    return IngredientModel.create_margherita_ingredients(groups, units)[
        "Тесто для пиццы"
    ]


def test_dish_model__create__fields_are_stored(groups, units):
    """Фабричный метод сохраняет имя, состав и рецепт блюда."""
    # Подготовка
    ingredients = _build_ingredients(groups, units)

    # Действия
    dish = DishModel.create("Тесто", ingredients, "Замесить.")

    # Проверки
    assert (dish.name, dish.ingredients, dish.recipe) == (
        "Тесто",
        ingredients,
        "Замесить.",
    )


def test_dish_model__ingredients__returns_copy(groups, units):
    """Изменение полученного списка не меняет состав блюда."""
    # Подготовка
    dish = DishModel.create("Тесто", _build_ingredients(groups, units), "Замесить.")

    # Действия
    dish.ingredients.clear()

    # Проверки
    assert len(dish.ingredients) == 4


def test_dish_model__ingredients__source_list_change_does_not_affect_dish(
    groups, units
):
    """Изменение исходного списка после создания блюда не меняет состав блюда."""
    # Подготовка
    ingredients = _build_ingredients(groups, units)
    dish = DishModel.create("Тесто", ingredients, "Замесить.")

    # Действия
    ingredients.clear()

    # Проверки
    assert len(dish.ingredients) == 4


def test_dish_model__empty_ingredients__zero_weight():
    """Рецепт с явно заданным пустым составом сохраняется с нулевым весом."""
    # Подготовка
    ingredients = []

    # Действия
    dish = DishModel.create("Смесь", ingredients, "Смешать.")

    # Проверки
    assert dish.ingredients == []
    assert dish.calculate_brutto() == dish.calculate_netto() == 0


@pytest.mark.parametrize("value", ["состав", None, [object()], [None]])
def test_dish_model__create__invalid_ingredients_raises(value):
    """Неверный тип состава или его элементы вызывают исключение валидации."""
    # Подготовка
    recipe = "Замесить."

    # Действия
    with pytest.raises(ValidationException) as exc_info:
        DishModel.create("Тесто", value, recipe)

    # Проверки
    assert isinstance(exc_info.value, ValidationException)


@pytest.mark.parametrize("value", ["", "   ", None, 5])
def test_dish_model__create__invalid_recipe_raises(value, groups, units):
    """Пустой рецепт или не строка вызывают исключение валидации."""
    # Подготовка
    ingredients = _build_ingredients(groups, units)

    # Действия
    with pytest.raises(ValidationException) as exc_info:
        DishModel.create("Тесто", ingredients, value)

    # Проверки
    assert isinstance(exc_info.value, ValidationException)


def test_dish_model__create_margherita__dishes_with_recipe_steps(groups, units):
    """Фабрика возвращает тесто (4 шага) и пиццу (7 шагов) с рецептами."""
    # Подготовка
    # Справочники подготовлены фикстурами groups и units.

    # Действия
    dough, pizza = DishModel.create_margherita_dishes(groups, units)

    # Проверки
    assert (dough.name, len(dough.recipe.splitlines())) == ("Тесто для пиццы", 4)
    assert (pizza.name, len(pizza.recipe.splitlines())) == ("Пицца Маргарита", 7)


def test_dish_model__create_margherita__ingredients_count(groups, units):
    """У теста 4 ингредиента, у пиццы — 6 (включая тесто)."""
    # Подготовка
    # Справочники подготовлены фикстурами groups и units.

    # Действия
    dough, pizza = DishModel.create_margherita_dishes(groups, units)

    # Проверки
    assert (len(dough.ingredients), len(pizza.ingredients)) == (4, 6)


def test_dish_model__create_margherita__pizza_contains_dough_dish(groups, units):
    """Полуфабрикат «Тесто для пиццы» входит в пиццу тем же объектом блюда."""
    # Подготовка
    # Справочники подготовлены фикстурами groups и units.

    # Действия
    dough, pizza = DishModel.create_margherita_dishes(groups, units)

    # Проверки
    assert pizza.ingredients[0] is dough


def test_dish_model__calculate_netto__nested_dish_is_counted_recursively(groups, units):
    """Нетто пиццы включает нетто теста: тесто 160 г, пицца 160 + 291 = 451 г."""
    # Подготовка
    dough, pizza = DishModel.create_margherita_dishes(groups, units)

    # Действия
    weights = (dough.calculate_netto(), pizza.calculate_netto())

    # Проверки
    assert weights == (160, 451)


def test_dish_model__calculate_brutto__nested_dish_is_counted_recursively(
    groups, units
):
    """Брутто пиццы включает брутто теста: тесто 160 г, пицца 160 + 291 = 451 г."""
    # Подготовка
    dough, pizza = DishModel.create_margherita_dishes(groups, units)

    # Действия
    weights = (dough.calculate_brutto(), pizza.calculate_brutto())

    # Проверки
    assert weights == (160, 451)


def test_dish_model__calculate__nested_dish_change_changes_weight(groups, units):
    """Изменение ингредиента теста (мука: брутто 200) меняет вес пиццы."""
    # Подготовка
    dough, pizza = DishModel.create_margherita_dishes(groups, units)
    dough.ingredients[0].brutto = 200

    # Действия
    weights = (pizza.calculate_brutto(), pizza.calculate_netto())

    # Проверки
    assert weights == (501, 451)


def test_dish_model__calculate__netto_and_brutto_differ_when_loss(groups, units):
    """Нетто и брутто считаются независимо: при потерях они различаются."""
    # Подготовка
    dough = DishModel.create_margherita_dishes(groups, units)[0]
    dough.ingredients[0].brutto = 200

    # Действия
    weights = (dough.calculate_brutto(), dough.calculate_netto())

    # Проверки
    assert weights == (210, 160)


def test_dish_model__calculate__add_ingredient_increases_weight(groups, units):
    """Добавление ингредиента (томаты: брутто 180, нетто 150) увеличивает вес."""
    # Подготовка
    dough, pizza = DishModel.create_margherita_dishes(groups, units)
    tomatoes = pizza.ingredients[1]
    tomatoes.brutto = 180

    # Действия
    dough.ingredients = [*dough.ingredients, tomatoes]
    weights = (dough.calculate_brutto(), dough.calculate_netto())

    # Проверки
    assert weights == (340, 310)


def test_dish_model__calculate__remove_ingredient_decreases_weight(groups, units):
    """Исключение муки (150 г) уменьшает вес теста со 160 до 10 г."""
    # Подготовка
    dough = DishModel.create_margherita_dishes(groups, units)[0]

    # Действия
    dough.ingredients = dough.ingredients[1:]
    weights = (dough.calculate_brutto(), dough.calculate_netto())

    # Проверки
    assert weights == (10, 10)
