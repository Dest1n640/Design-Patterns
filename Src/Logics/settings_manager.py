from typing import Self

from Src.Core.abstract_manager import AbstractManager
from Src.Core.event_type import EventType
from Src.Core.validation import Validation
from Src.Logics.deserialize_factory import DeserializeFactory
from Src.Logics.Logger import events
from Src.Logics.serialize_factory import SerializeFactory
from Src.Models.settings_model import SettingsModel


class SettingsManager(AbstractManager):
    """Класс менеджера настроек — singleton, читает настройки из json-файла."""

    _DEFAULT_FILE_NAME = "settings.json"
    _instance = None

    def __new__(cls) -> Self:
        """Возвращает единственный экземпляр менеджера настроек."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        """Конструктор: состояние создаётся один раз для единственного экземпляра."""
        if hasattr(self, "_settings"):
            return
        super().__init__()
        self._settings = SettingsModel()
        self._settings.on_change = self._publish_change

    @staticmethod
    def _publish_change(field: str) -> None:
        events.publish(EventType.SETTINGS_CHANGED, field=field)

    @property
    def settings(self) -> SettingsModel:
        """Возвращает модель настроек."""
        return self._settings

    def load(self) -> bool:
        """Восстанавливает модель настроек через общую фабрику десериализации."""
        data = Validation.validate_instance(
            self._data, dict, "settings", "Настройки должны быть json-объектом"
        )
        settings = DeserializeFactory().convert(data)
        settings = Validation.validate_instance(
            settings, SettingsModel, "settings", "Ожидается модель настроек"
        )
        previous = self._settings
        previous.on_change = None
        self._settings = settings
        settings.on_change = self._publish_change
        if self.is_loaded:
            serializer = SerializeFactory()
            before = serializer.convert(previous)
            after = serializer.convert(settings)
            # При отсутствии id фабрика генерирует его при каждом чтении.
            if "id" not in data["organization"]:
                before["organization"].pop("id")
                after["organization"].pop("id")
            if "id" not in data:
                after.pop("id")
            for field, value in after.items():
                if before[field] != value:
                    self._publish_change(field)
        return True
