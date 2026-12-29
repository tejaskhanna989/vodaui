from __future__ import annotations
from dataclasses import dataclass, field
from typing import List
import time

@dataclass
class Notification:
    id: int
    app_id: str
    title: str
    body: str
    created_at: float = field(default_factory=time.time)
    read: bool = False


class NotificationService:
    def __init__(self):
        self._items: List[Notification] = []
        self._next = 1

    def push(self, app_id: str, title: str, body: str) -> Notification:
        n = Notification(self._next, app_id, title, body)
        self._next += 1
        self._items.insert(0, n)
        return n

    def list(self) -> List[Notification]:
        return list(self._items)

    def dismiss(self, notification_id: int) -> bool:
        before = len(self._items)
        self._items = [n for n in self._items if n.id != notification_id]
        return len(self._items) != before

    def clear(self) -> None:
        self._items.clear()

    def unread_count(self) -> int:
        return sum(1 for n in self._items if not n.read)
