import asyncio
import logging
from typing import Coroutine, Sequence

from simpcity.shared.metaclasses import SingletonMeta


class Tasks(metaclass=SingletonMeta):
    def __init__(self):
        self._logger = logging.getLogger("tasks")
        self._tasks: set[asyncio.Task] = set()
        self._condition = asyncio.Condition()

    async def run(self, task: Coroutine) -> None:
        async with self._condition:
            task = asyncio.create_task(self._task(task))
            self._tasks.add(task)

    async def run_all(self, tasks: Sequence[Coroutine]) -> None:
        for task in tasks:
            await self.run(task)

    async def wait(self) -> None:
        async with self._condition:
            await self._condition.wait_for(
                lambda: not self._tasks
            )

    async def _task(self, task: Coroutine) -> None:
        try:
            await task

        except Exception as e:
            self._logger.exception(e)

        finally:
            async with self._condition:
                self._tasks.discard(asyncio.current_task())
                self._condition.notify_all()