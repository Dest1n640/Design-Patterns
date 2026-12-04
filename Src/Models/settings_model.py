from collections.abc import Callable
from functools import wraps

from Src.Core.abstract_model import AbstractModel
from Src.Core.report_type import ReportType
from Src.Core.validation import Validation
from Src.Models.organization_model import OrganizationModel


def _notify_change(setter):
    """Сообщает об изменении параметра после проверки и присваивания."""
    field = setter.__name__

    @wraps(setter)
    def set_value(settings, value):
        on_change = settings.on_change
        if on_change is None:
            return setter(settings, value)
        previous = getattr(settings, field)
        setter(settings, value)
        current = getattr(settings, field)
        if isinstance(current, OrganizationModel):
            previous = vars(previous) if previous is not None else None
            current = vars(current)
        if previous != current:
            on_change(field)

    return set_value


class SettingsModel(AbstractModel):
    """Класс модели настроек приложения."""

    # Подписка принадлежит экземпляру и не переносится при clone/replace_state.
    __slots__ = ("on_change",)

    def __init__(self) -> None:
        """Конструктор пустой модели: значения появятся после загрузки настроек."""
        super().__init__()
        self.on_change: Callable[[str], None] | None = None
        self.__organization: OrganizationModel | None = None
        self.__boss_name = ""
        self.__accountant_name = ""
        self.__first_start = False
        self.__response_format: ReportType | None = None

    @property
    def organization(self) -> OrganizationModel | None:
        """Возвращает организацию; None, пока настройки не загружены."""
        return self.__organization

    @property
    def boss_name(self) -> str:
        """Возвращает ФИО руководителя организации."""
        return self.__boss_name

    @property
    def accountant_name(self) -> str:
        """Возвращает ФИО главного бухгалтера организации."""
        return self.__accountant_name

    @property
    def first_start(self) -> bool:
        """Возвращает признак первого запуска приложения."""
        return self.__first_start

    @property
    def response_format(self) -> ReportType | None:
        """Возвращает формат ответа из настроек; None, пока настройки не загружены."""
        return self.__response_format

    @organization.setter
    @_notify_change
    def organization(self, value: OrganizationModel) -> None:
        """Устанавливает организацию."""
        self.__organization = Validation.validate_instance(
            value, OrganizationModel, "organization", "Организация указана некорректно"
        )

    @boss_name.setter
    @_notify_change
    def boss_name(self, value: str) -> None:
        """Устанавливает ФИО руководителя организации."""
        self.__boss_name = Validation.validate_string(value, "boss_name")

    @accountant_name.setter
    @_notify_change
    def accountant_name(self, value: str) -> None:
        """Устанавливает ФИО главного бухгалтера организации."""
        self.__accountant_name = Validation.validate_string(value, "accountant_name")

    @first_start.setter
    @_notify_change
    def first_start(self, value: bool) -> None:
        """Устанавливает признак первого запуска приложения."""
        self.__first_start = Validation.validate_instance(
            value, bool, "first_start", "Признак первого запуска должен быть bool"
        )

    @response_format.setter
    @_notify_change
    def response_format(self, value: ReportType) -> None:
        """Устанавливает формат ответа (тип отчёта) по умолчанию."""
        self.__response_format = Validation.validate_instance(
            value, ReportType, "response_format", "Формат ответа указан некорректно"
        )
