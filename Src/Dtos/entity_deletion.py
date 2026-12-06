from Src.Core.abstract_model import AbstractModel
from Src.Core.event_type import EventType
from Src.Core.exception import ValidationException
from Src.Core.validation import Validation


class EntityDeletion:
    """Изменения подписчиков, которые нужно сохранить вместе с удалением."""

    def __init__(self, model: AbstractModel) -> None:
        self.model = model
        self.__replacements: dict[str, tuple[AbstractModel, AbstractModel]] = {}
        self.logs: list[tuple[EventType, dict[str, str | int]]] = []

    @property
    def model(self) -> AbstractModel:
        return self.__model

    @model.setter
    def model(self, value: AbstractModel) -> None:
        self.__model = Validation.validate_instance(
            value, AbstractModel, "model", "Ожидается доменная модель"
        )

    @property
    def replacements(self) -> dict[str, tuple[AbstractModel, AbstractModel]]:
        return self.__replacements.copy()

    @replacements.setter
    def replacements(
        self, value: dict[str, tuple[AbstractModel, AbstractModel]]
    ) -> None:
        Validation.validate_instance(
            value, dict, "replacements", "Ожидается словарь замен"
        )
        for key, pair in value.items():
            if not isinstance(pair, tuple) or len(pair) != 2:
                raise ValidationException("replacements", "Ожидается пара моделей")
            original, updated = pair
            if (
                not isinstance(original, AbstractModel)
                or type(updated) is not type(original)
                or original is updated
                or key != original.id
                or key != updated.id
            ):
                raise ValidationException(
                    "replacements", "Ожидается модель и её копия с тем же кодом"
                )
        self.__replacements = value.copy()

    def set_field(self, model: AbstractModel, field_name: str, value: object) -> None:
        """Изменяет поле в рабочей копии модели."""
        Validation.validate_instance(
            model, AbstractModel, "model", "Ожидается доменная модель"
        )
        field_name = Validation.validate_string(field_name, "field_name")
        prop = getattr(type(model), field_name, None)
        if not isinstance(prop, property) or prop.fset is None:
            raise ValidationException(
                "field_name", f"Поле '{field_name}' недоступно для изменения"
            )
        pair = self.__replacements.get(model.id)
        updated = pair[1] if pair else model.clone()
        try:
            setattr(updated, field_name, value)
        except (AttributeError, TypeError) as error:
            raise ValidationException(
                "field_name", f"Не удалось изменить поле '{field_name}'"
            ) from error
        self.__replacements[model.id] = (model, updated)
