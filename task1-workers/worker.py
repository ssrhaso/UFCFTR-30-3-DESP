"""Run the job workers of one process until Ctrl+C.

    python worker.py payment    FN2 process_payment: only the job types with the prefix g5-
    python worker.py order      FN1 process_order: the plain job types

The module cluster is shared by all groups. Other groups use the same plain job type
names, so a worker for FN1 can take their jobs, and their workers can take ours.
"""

import argparse
import asyncio
import logging

from pyzeebe import ZeebeClient, ZeebeTaskRouter, ZeebeWorker

import handlers
from connection import create_channel


def tasks_for(process: str) -> list:
    prefixed = [task for task in handlers.router.tasks if task.type.startswith(handlers.FN2_PREFIX)]
    plain = [task for task in handlers.router.tasks if not task.type.startswith(handlers.FN2_PREFIX)]
    return prefixed if process == "payment" else plain


async def main(process: str) -> None:
    channel = create_channel()
    handlers.set_client(ZeebeClient(channel))
    router = ZeebeTaskRouter()
    router.tasks = tasks_for(process)
    worker = ZeebeWorker(channel, name=f"desp-g5-{process}-workers")
    worker.include_router(router)
    types = sorted(task.type for task in router.tasks)
    logging.info("Waiting for jobs of %d types: %s", len(types), ", ".join(types))
    await worker.work()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("process", choices=["payment", "order"])
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("pyzeebe").setLevel(logging.WARNING)
    try:
        asyncio.run(main(parser.parse_args().process))
    except KeyboardInterrupt:
        logging.info("Stopped")
