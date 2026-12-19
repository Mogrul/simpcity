import asyncio
import inspect
import logging
from collections.abc import Callable
from typing import Coroutine, Sequence


class Tasks:
    def __init__(self):
        self._logger = logging.getLogger("tasks")
        self._tasks: set[asyncio.Task] = set()
        self._condition = asyncio.Condition()

    async def execute(self, task: Coroutine, callback: Callable | None = None, **kwargs) -> None:
        """
        Executes an awaitable task concurrently.

        :param task: The task to execute.
        :param callback: A callback to execute when the task is completed.
        :param kwargs: Args to pass to the callback.
        :return:
        """
        async with self._condition:
            task = asyncio.create_task(self._task(task, callback, **kwargs))
            self._tasks.add(task)

    async def execute_all(self, tasks: Sequence[Coroutine | tuple[Coroutine, Callable]], **kwargs) -> None:
        """
        Executes all awaitable tasks concurrently.

        :param tasks: Tasks to execute.
        :param kwargs: Args to pass to all the callbacks.
        :return:
        """
        for task in tasks:
            if isinstance(task, tuple):
                task, callback = task
                await self.execute(task, callback, **kwargs)

            else:
                await self.execute(task, **kwargs)

    async def wait(self) -> None:
        """
        Waits until all tasks are completed.
        :return:
        """
        async with self._condition:
            await self._condition.wait_for(
                lambda: not self._tasks
            )

    async def _task(self, task: Coroutine, callback: Callable | None = None, **kwargs) -> None:
        """
        Handles executing an awaitable task and calling the callback with error handling.

        :param task: The task to execute.
        :param callback: The callback to execute when the task is completed.
        :param kwargs: The args to pass to the callback.
        :return:
        """
        try:
            result = await task

            if result and callback:
                callback_result = callback(result, **kwargs)

                if inspect.isawaitable(callback_result):
                    await callback_result

        except Exception as e:
            self._logger.error(f"Error in task: {e}")

        finally:
            async with self._condition:
                self._tasks.discard(asyncio.current_task())
                self._condition.notify_all()