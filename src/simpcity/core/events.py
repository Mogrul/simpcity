import asyncio
import logging
from collections import defaultdict
from typing import Callable, Any

from simpcity.core.tasks import Tasks
from simpcity.shared.metaclasses import SingletonMeta


class Events(metaclass=SingletonMeta):
    def __init__(self):
        self._logger = logging.getLogger("events")
        self._subscribers: dict[type, list[Callable]] = defaultdict(list)
        self._lock = asyncio.Lock()
        self._tasks = Tasks()

    def subscribe(self, event: type, callback: Callable) -> None:
        self._subscribers[event].append(callback)

    async def publish(self, event: Any) -> None:
        async with self._lock:
            callbacks = self._subscribers[type(event)]

        await self._tasks.run_all([
            callback(event)
            for callback in callbacks
        ])