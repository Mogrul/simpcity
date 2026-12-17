import asyncio
import logging

from tldextract import tldextract

from simpcity.core.database import Database
from simpcity.core.network import Network
from simpcity.core.task_manager import TaskManager
from simpcity.shared.enums import DomainType
from simpcity.shared.models import Creator, Post
from simpcity.support.goonbox import GoonBox


class SupportManager:
    def __init__(self, task_manager: TaskManager, network: Network, database: Database):
        self._logger = logging.getLogger("support_manager")
        self._task_manager = task_manager
        self._network = network
        self._database = database
        self._lock = asyncio.Lock()

        self._domain_name_map = {
            "goonbox": DomainType.GOONBOX,
            "cuckcapital": DomainType.GOONBOX,
        }
        self._domain_map = {
            DomainType.GOONBOX: GoonBox,
        }
        self._running_domains = {}

    async def add_posts(self, creator: Creator, posts: set[Post]) -> None:
        for post in posts:
            for i, url in enumerate(post.urls):
                extracted = tldextract.extract(url)

                if not (domain_type := self._domain_name_map.get(extracted.domain)):
                    continue

                domain_cls = self._domain_map[domain_type]

                async with self._lock:
                    if domain_cls in self._running_domains:
                        domain = self._running_domains[domain_cls]

                    else:
                        domain = domain_cls(
                            task_manager=self._task_manager,
                            network=self._network,
                            database=self._database,
                        )
                        self._running_domains[domain_cls] = domain

                await domain.add_url(creator, post, url, i)