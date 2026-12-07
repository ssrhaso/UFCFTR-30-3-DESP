"""Run the job workers of one process until Ctrl+C.

    python worker.py order      FN1 process_order, and the hand-over g5-start-payment
    python worker.py payment    FN2 process_payment
    python worker.py settlement P07 settle_producer_payments

The module cluster is shared by all groups, and other groups use the same plain job type
names. All our job types have the prefix g5-, so no other worker takes our jobs.
"""

import argparse
import asyncio
import logging

from pyzeebe import ZeebeClient, ZeebeTaskRouter, ZeebeWorker

import handlers
from connection import create_channel


JOB_TYPES = {"order": handlers.FN1_JOB_TYPES, "payment": handlers.FN2_JOB_TYPES,
             "settlement": handlers.P07_JOB_TYPES}


def tasks_for(process: str) -> list:
    types = JOB_TYPES[process]
    return [task for task in handlers.router.tasks if task.type in types]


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
    parser.add_argument("process", choices=["payment", "order", "settlement"])
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("pyzeebe").setLevel(logging.WARNING)
    try:
        asyncio.run(main(parser.parse_args().process))
    except KeyboardInterrupt:
        logging.info("Stopped")
