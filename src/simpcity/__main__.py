import asyncio

from simpcity.core.database import Database
from simpcity.core.event_manager import EventManager
from simpcity.core.network import Network
from simpcity.core.simpcity import SimpCity
from simpcity.core.task_manager import TaskManager
from simpcity.shared.cli import Args
from simpcity.shared.logger import configure_logger


async def main() -> None:
    args = Args()
    configure_logger(args.debug)
    task_manager = TaskManager()
    database = Database()
    event_manager = EventManager(task_manager)
    network = Network(args, event_manager)
    simpcity = SimpCity(args, network, event_manager, task_manager, database)

    try:
        await database.connect()
        await simpcity.run()
        await task_manager.wait_for_tasks()

    finally:
        await database.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        pass