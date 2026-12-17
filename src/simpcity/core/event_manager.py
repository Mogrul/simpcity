import asyncio
import logging
from collections import defaultdict
from typing import Callable, Any

from simpcity.core.task_manager import TaskManager


class EventManager:
    def __init__(self, task_manager: TaskManager) -> None:
        self._logger = logging.getLogger("event_manager")
        self._task_manager = task_manager
        self._subscribers = defaultdict(list)

    def subscribe(self, event: type, callback: Callable) -> None:
        self._subscribers[event].append(callback)

    async def announce(self, event: Any) -> None:
        await self._task_manager.execute_all([
            callback(event)
            for callback in self._subscribers[type(event)]
        ])