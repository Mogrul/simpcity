import asyncio

from simpcity.core.events import Events
from simpcity.core.network import Network
from simpcity.core.simpcity import Simpcity
from simpcity.core.tasks import Tasks
from simpcity.shared.config import Config
from simpcity.shared.logger import configure_logger


async def main() -> None:
    config = Config()
    configure_logger(config.debug)
    network = Network()
    events = Events()
    tasks = Tasks()
    simpcity = Simpcity()

    try:
        await simpcity.run()
        await tasks.wait()

    finally:
        for obj in simpcity.metadata_objs.values():
            await obj.close()

        await network.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        pass