from Src.Core.abstract_model import AbstractModel
from Src.Core.report_type import ReportType
from Src.Core.validation import Validation
from Src.Models.organization_model import OrganizationModel


class SettingsModel(AbstractModel):
    """Класс модели настроек приложения."""

    __slots__ = ("on_change",)

    def __init__(self) -> None:
        """Конструктор пустой модели: значения появятся после загрузки настроек."""
        super().__init__()
        self.on_change = None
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
    def organization(self, value: OrganizationModel) -> None:
        """Устанавливает организацию."""
        previous = self.__organization
        self.__organization = Validation.validate_instance(
            value, OrganizationModel, "organization", "Организация указана некорректно"
        )
        if self.on_change is not None and (
            previous is None or vars(previous) != vars(value)
        ):
            self.on_change("organization")

    @boss_name.setter
    def boss_name(self, value: str) -> None:
        """Устанавливает ФИО руководителя организации."""
        previous = self.__boss_name
        self.__boss_name = Validation.validate_string(value, "boss_name")
        if self.on_change is not None and previous != self.__boss_name:
            self.on_change("boss_name")

    @accountant_name.setter
    def accountant_name(self, value: str) -> None:
        """Устанавливает ФИО главного бухгалтера организации."""
        previous = self.__accountant_name
        self.__accountant_name = Validation.validate_string(value, "accountant_name")
        if self.on_change is not None and previous != self.__accountant_name:
            self.on_change("accountant_name")

    @first_start.setter
    def first_start(self, value: bool) -> None:
        """Устанавливает признак первого запуска приложения."""
        previous = self.__first_start
        self.__first_start = Validation.validate_instance(
            value, bool, "first_start", "Признак первого запуска должен быть bool"
        )
        if self.on_change is not None and previous != self.__first_start:
            self.on_change("first_start")

    @response_format.setter
    def response_format(self, value: ReportType) -> None:
        """Устанавливает формат ответа (тип отчёта) по умолчанию."""
        previous = self.__response_format
        self.__response_format = Validation.validate_instance(
            value, ReportType, "response_format", "Формат ответа указан некорректно"
        )
        if self.on_change is not None and previous != self.__response_format:
            self.on_change("response_format")
