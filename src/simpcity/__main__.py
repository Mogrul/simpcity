import asyncio

from simpcity.core.hashing import Hashing
from simpcity.core.network import Network
from simpcity.core.simpcity import SimpCity
from simpcity.core.tasks import Tasks
from simpcity.shared.cli import Args
from simpcity.shared.logger import configure_logger


async def main() -> None:
    args = Args()
    configure_logger(args.debug)
    tasks = Tasks()
    network = Network(args.cookies_file)
    hashing = Hashing(
        ffmpeg_file=args.ffmpeg_file,
        ffprobe_file=args.ffprobe_file,
    )
    simpcity = SimpCity(
        tasks=tasks,
        network=network,
        hashing=hashing,
        download_folder=args.download_folder,
        creators=args.creators,
    )

    try:
        await simpcity.run()
        await tasks.wait()

    finally:
        await network.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        pass