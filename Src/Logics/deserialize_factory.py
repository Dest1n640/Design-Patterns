from collections.abc import Callable
from functools import partial

from Src.Core.abstract_convertor import AbstractConvertor
from Src.Core.abstract_model import AbstractModel
from Src.Core.common import Common
from Src.Core.exception import ConflictException, ValidationException
from Src.Logics.Convertors.basic_deserialize import BasicDeserialize
from Src.Logics.Convertors.collection_deserialize import CollectionDeserialize
from Src.Logics.Convertors.datetime_deserialize import DatetimeDeserialize
from Src.Logics.Convertors.enum_deserialize import EnumDeserialize
from Src.Logics.Convertors.reference_deserialize import ReferenceDeserialize
from Src.Logics.entity_type import EntityType
from Src.Logics.serialize_factory import SerializeFactory
from Src.Models.nomenclature_model import NomenclatureModel
from Src.Models.recipe_component import RecipeComponent
from Src.Models.settings_model import SettingsModel


class DeserializeFactory(AbstractConvertor):
    """Фабрика восстановления моделей из словарей и списков JSON."""

    def __init__(
        self,
        find_model: Callable[[str], AbstractModel | None] | None = None,
        excluded_model: AbstractModel | None = None,
    ) -> None:
        """Получает типы моделей и поиск общих экземпляров для восстановления графа."""
        self.__model_types = {
            entity_type.value.__name__: entity_type.value for entity_type in EntityType
        }
        self.__model_types[SettingsModel.__name__] = SettingsModel
        self.__models: dict[str, AbstractModel] = {}
        self.__find_model = find_model
        self.__excluded_model = excluded_model

    @property
    def models(self) -> list[AbstractModel]:
        """Возвращает уникальные модели последней успешной десериализации."""
        return list(self.__models.values())

    def convert(
        self,
        source: object,
        existing_models: list[AbstractModel] | None = None,
    ) -> object:
        """Восстанавливает граф с единым экземпляром каждой модели по id."""
        models = {
            model.id: model
            for model in existing_models or []
            if model is not self.__excluded_model
        }
        legacy_components = []
        result = self._convert(source, models, legacy_components)
        if legacy_components and self.__find_model is None:
            positions = [
                model for model in models.values() if type(model) is NomenclatureModel
            ]
            for component in legacy_components:
                component.bind_nomenclature(positions)
        self.__models = models
        return result

    def _convert(
        self,
        source: object,
        models: dict[str, AbstractModel],
        legacy_components: list[RecipeComponent],
    ) -> object:
        """Рекурсивно восстанавливает данные в пределах одного графа моделей."""
        convert = partial(
            self._convert, models=models, legacy_components=legacy_components
        )
        if isinstance(source, list):
            return CollectionDeserialize(convert).convert(source)
        if not isinstance(source, dict):
            if source is None or isinstance(source, str | int | float):
                return source
            raise ValidationException("source", "Ожидаются данные из JSON")
        if "type" not in source:
            return CollectionDeserialize(convert).convert(source)

        type_name = source.get("type")
        if not isinstance(type_name, str) or type_name not in self.__model_types:
            raise ValidationException("type", "Неизвестный тип модели")
        model_class = self.__model_types[type_name]
        field_types = Common.get_field_types(model_class)
        model_data = {
            key: value
            for key, value in source.items()
            if key == "type" or key in field_types
        }
        convertors: list[AbstractConvertor] = [
            BasicDeserialize(),
            DatetimeDeserialize(field_types),
            EnumDeserialize(field_types),
            ReferenceDeserialize(convert),
            CollectionDeserialize(convert),
        ]
        fields = {}
        for convertor in convertors:
            fields.update(convertor.convert(model_data))
        for field in model_data:
            if field not in fields:
                raise ValidationException(field, "Ожидаются данные из JSON")

        model = model_class()
        for field in field_types:
            if field in source:
                setattr(model, field, fields[field])
        model.validate()
        existing = models.get(model.id)
        if existing is None and self.__find_model is not None:
            existing = self.__find_model(model.id)
            if existing is self.__excluded_model:
                existing = None
        if existing is not None:
            if (
                type(existing) is model_class
                and isinstance(model, RecipeComponent)
                and "nomenclature" not in source
                and not existing.needs_nomenclature()
            ):
                model.nomenclature = existing.nomenclature
            serializer = SerializeFactory()
            if type(existing) is not model_class or (
                serializer.convert(existing) != serializer.convert(model)
            ):
                raise ConflictException(
                    "id", f"Противоречивые данные модели с кодом '{model.id}'"
                )
            models[model.id] = existing
            return existing
        models[model.id] = model
        if isinstance(model, RecipeComponent) and "nomenclature" not in source:
            legacy_components.append(model)
        return model
