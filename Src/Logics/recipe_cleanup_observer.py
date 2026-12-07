from Src.Core.abstract_observer import AbstractObserver
from Src.Core.event_type import EventType
from Src.Core.exception import ConflictException
from Src.Dtos.entity_deletion import EntityDeletion
from Src.Logics.storage_manager import StorageManager
from Src.Models.nomenclature_model import NomenclatureModel


class RecipeCleanupObserver(AbstractObserver):
    """Готовит очистку состава блюд перед удалением позиции справочника."""

    def __init__(self, storage: StorageManager) -> None:
        """Использует те же коллекции, в которых выполняется удаление."""
        self._storage = storage

    def handle(self, event: object) -> None:
        """Отвязывает строки ингредиентов и убирает их из всех блюд."""
        if not isinstance(event, EntityDeletion):
            return
        position = event.model
        if type(position) is not NomenclatureModel:
            return

        dishes = self._storage.get_entities("dishes")
        removed_ids = set()
        ambiguous_ids = set()
        other_positions = None
        for item in [*self._storage.get_entities("ingredients"), *dishes]:
            if item.nomenclature is position:
                event.set_field(item, "nomenclature", None)
                removed_ids.add(item.id)
            elif item.needs_nomenclature() and item.matches_position(position):
                if other_positions is None:
                    other_positions = [
                        other
                        for other in self._storage.nomenclature
                        if other is not position and other.name == position.name
                    ]
                if any(item.matches_position(other) for other in other_positions):
                    ambiguous_ids.add(item.id)
                else:
                    removed_ids.add(item.id)

        if not (removed_ids or ambiguous_ids):
            return
        for dish in dishes:
            ingredients = dish.ingredients
            if ambiguous_ids and any(item.id in ambiguous_ids for item in ingredients):
                raise ConflictException(
                    "nomenclature", "Укажите позицию справочника для компонента рецепта"
                )
            remaining = [item for item in ingredients if item.id not in removed_ids]
            removed_count = len(ingredients) - len(remaining)
            if removed_count:
                event.set_field(dish, "ingredients", remaining)
                event.logs.append(
                    (
                        EventType.RECIPE_CLEANED,
                        {
                            "dish_id": dish.id,
                            "nomenclature_id": position.id,
                            "removed_count": removed_count,
                        },
                    )
                )
