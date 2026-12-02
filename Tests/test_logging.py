import json
from datetime import UTC, datetime
from unittest.mock import Mock

from Src.Core.abstract_observer import AbstractObserver
from Src.Core.event_type import EventType
from Src.Dtos.log_event import LogEvent
from Src.Logics.Logger.event_publisher import EventPublisher
from Src.Logics.Logger.logger import Logger


def test_publisher__subscription_and_removal__each_subscriber_notified_once():
    publisher = EventPublisher()
    first, second = Mock(spec=AbstractObserver), Mock(spec=AbstractObserver)
    publisher.subscribe(first)
    publisher.subscribe(first)
    publisher.subscribe(second)
    publisher.publish(EventType.ENTITY_READ, entity_id="1")
    publisher.unsubscribe(first)
    publisher.publish(EventType.ENTITY_DELETED, entity_id="1")

    first.handle.assert_called_once()
    event = first.handle.call_args.args[0]
    assert event is second.handle.call_args_list[0].args[0]
    assert event.details == {"entity_id": "1"}
    assert isinstance(event.occurred_at, datetime) and event.occurred_at.tzinfo
    assert second.handle.call_args.args[0].event_type == EventType.ENTITY_DELETED


def test_logger__journal_unavailable__event_written_to_stderr(tmp_path, capsys):
    event = LogEvent(EventType.ENTITY_READ, datetime.now(UTC), {"entity_id": "группа"})
    Logger(tmp_path).handle(event)
    assert '"entity_id": "группа"' in capsys.readouterr().err


def test_logger__non_utf8_entity_id__json_line_can_be_read(tmp_path):
    path = tmp_path / "events.jsonl"
    event = LogEvent(EventType.ENTITY_READ, datetime.now(UTC), {"entity_id": "\ud800"})
    Logger(path).handle(event)
    assert json.loads(path.read_text(encoding="utf-8"))["details"] == event.details
