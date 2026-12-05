from enum import StrEnum


class EventType(StrEnum):
    """Виды событий приложения, доступные подписчикам."""

    ENTITY_CREATED = "entity_created"
    ENTITY_READ = "entity_read"
    ENTITY_UPDATED = "entity_updated"
    ENTITY_DELETED = "entity_deleted"
    STOCK_MOVEMENT_CHANGED = "stock_movement_changed"
    WEB_METHOD_CALLED = "web_method_called"
    SETTINGS_CHANGED = "settings_changed"
    RECIPE_CLEANED = "recipe_cleaned"
