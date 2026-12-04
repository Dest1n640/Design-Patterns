from dataclasses import dataclass, field

from Src.Core.abstract_model import AbstractModel
from Src.Core.event_type import EventType


@dataclass
class EntityDeletion:
    """Изменения подписчиков, которые нужно сохранить вместе с удалением."""

    model: AbstractModel
    replacements: dict[str, tuple[AbstractModel, AbstractModel]] = field(
        default_factory=dict
    )
    logs: list[tuple[EventType, dict[str, str | int]]] = field(default_factory=list)

    def edit[T: AbstractModel](self, model: T) -> T:
        """Возвращает рабочую копию, общую для изменений одной модели."""
        if model.id not in self.replacements:
            self.replacements[model.id] = (model, model.clone())
        return self.replacements[model.id][1]
