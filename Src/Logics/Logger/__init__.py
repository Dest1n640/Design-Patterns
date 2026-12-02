from pathlib import Path

from Src.Logics.Logger.event_publisher import EventPublisher
from Src.Logics.Logger.logger import Logger

events = EventPublisher()
events.subscribe(Logger(Path(__file__).resolve().parents[3] / "application.jsonl"))
