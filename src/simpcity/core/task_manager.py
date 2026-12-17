import asyncio
import logging
from typing import Coroutine, Sequence, Callable


class TaskManager:
    def __init__(self):
        self._logger = logging.getLogger("task_manager")
        self._tasks = set()
        self._condition = asyncio.Condition()

    async def execute(self, task: Coroutine, callback: Callable | None = None) -> None:
        async with self._condition:
            task = asyncio.create_task(self._run_task(task, callback))
            self._tasks.add(task)

    async def execute_all(self, tasks: Sequence[Coroutine], callback: Callable | None = None) -> None:
        for task in tasks:
            await self.execute(task, callback)

    async def wait_for_tasks(self) -> None:
        async with self._condition:
            await self._condition.wait_for(
                lambda: not self._tasks
            )

    async def _run_task(self, task: Coroutine, callback: Callable | None = None) -> None:
        try:
            result = await task

            if callback and result is not None:
                await callback(result)

        except Exception as e:
            self._logger.exception(e)

        finally:
            async with self._condition:
                self._tasks.discard(asyncio.current_task())
                self._condition.notify_all()