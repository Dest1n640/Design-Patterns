import inspect  # интроспекция
from typing import Self, get_type_hints

from Src.Core.exception import ValidationException


class Common:
    """Набор общих статических методов."""

    @staticmethod
    def get_fields(source: object, is_common: bool = False) -> list[str]:
        """Возвращает публичные свойства модели; is_common — без списков и словарей."""
        if source is None:
            raise ValidationException("source", "Источник не указан")
        fields = []
        for name in dir(source):
            attribute = getattr(type(source), name, None)
            if name.startswith("_") or not isinstance(attribute, property):
                continue
            if is_common and isinstance(getattr(source, name), list | dict):
                continue
            fields.append(name)
        return fields

    @staticmethod
    def get_field_types(source: type) -> dict[str, object]:
        """Возвращает типы публичных свойств класса с сеттерами."""
        if not inspect.isclass(source):
            raise ValidationException(
                "source", "Ожидается класс для получения типов свойств"
            )
        field_types = {}
        for name, attribute in inspect.getmembers(source):
            if (
                name.startswith("_")
                or not isinstance(attribute, property)
                or attribute.fset is None
            ):
                continue
            setter_hints = get_type_hints(attribute.fset)
            setter_hints.pop("self", None)
            setter_hints.pop("return", None)
            field_types[name] = next(iter(setter_hints.values()), object)
        return field_types

    @staticmethod
    def get_fields_at_path(model_type: type, path: list[str]) -> dict[str, set[object]]:
        """Возвращает имена и типы свойств модели на выбранном уровне пути."""
        candidates: set[object] = {model_type}
        for name in path:
            candidates = Common._fields_for_types(candidates).get(name, set())
            if not candidates:
                return {}
        return Common._fields_for_types(candidates)

    @staticmethod
    def _fields_for_types(candidates: set[object]) -> dict[str, set[object]]:
        """Объединяет свойства всех доменных типов, доступных на одном уровне."""
        from Src.Core.abstract_model import AbstractModel

        fields: dict[str, set[object]] = {}
        for candidate in candidates:
            if not isinstance(candidate, type) or not issubclass(
                candidate, AbstractModel
            ):
                continue
            for name, annotation in Common.get_field_types(candidate).items():
                fields.setdefault(name, set()).update(
                    Common._unwrap_types(annotation, candidate)
                )
        return fields

    @staticmethod
    def _unwrap_types(annotation: object, owner: type) -> set[object]:
        """Раскрывает ссылки Self, списки и объединения типов."""
        if annotation is Self:
            return {owner}
        origin = getattr(annotation, "__origin__", None)
        arguments = getattr(annotation, "__args__", ())
        if arguments and (origin is list or not isinstance(origin, type)):
            return {
                value_type
                for option in arguments
                for value_type in Common._unwrap_types(option, owner)
            }
        return {annotation}
