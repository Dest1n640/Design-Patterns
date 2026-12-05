import json
import sys
from pathlib import Path
from threading import Lock

from Src.Core.abstract_observer import AbstractObserver
from Src.Dtos.log_event import LogEvent


class Logger(AbstractObserver):
    """Дописывает каждое событие в файловый журнал в формате JSON Lines."""

    def __init__(self, path: Path) -> None:
        """Запоминает путь к журналу."""
        self._path = path
        self._lock = Lock()

    def handle(self, event: object) -> None:
        """Записывает событие отдельной строкой UTF-8."""
        if not isinstance(event, LogEvent):
            return
        line = json.dumps(
            {
                "event_type": event.event_type,
                "occurred_at": event.occurred_at.isoformat(),
                "details": event.details,
            },
            ensure_ascii=False,
            allow_nan=False,
        )
        try:
            with (
                self._lock,
                self._path.open(
                    "a", encoding="utf-8", errors="backslashreplace"
                ) as journal,
            ):
                journal.write(line + "\n")
        except OSError as error:
            print(f"Не удалось записать журнал ({error}): {line}", file=sys.stderr)
