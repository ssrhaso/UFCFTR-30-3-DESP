"""Deploy process_order and process_payment with their forms, or only one process.

By default the files come from the branch origin/main (run "git fetch" first), so the
local branch does not matter. Use --dir to deploy the files of a folder instead.

    python deploy.py                 both processes and their four forms
    python deploy.py payment         only process_payment and its two forms
    python deploy.py settlement      only settle_producer_payments, its DMN table and its three forms
    python deploy.py payment --dir ../task1-bpmn/operational
"""

import argparse
import asyncio
import subprocess
import tempfile
from pathlib import Path

from pyzeebe import ZeebeClient

from connection import create_channel

PROCESSES = {
    "order": ["process-order.bpmn", "form-review-order.form", "form-amend-order.form"],
    "payment": ["process-payment.bpmn", "payment-details.form", "retry-or-cancel.form"],
    "settlement": ["settle-producer-payments.bpmn", "payout-decision.dmn", "approve-settlement-run.form",
                   "review-failed-payout.form", "chase-open-payouts.form"],
}
RESOURCES = PROCESSES["order"] + PROCESSES["payment"]
REPO = Path(__file__).resolve().parent.parent
FOLDER = "task1-bpmn/operational"


def export_from_git(ref: str, target: Path, names: list) -> None:
    for name in names:
        data = subprocess.run(["git", "-C", str(REPO), "show", f"{ref}:{FOLDER}/{name}"],
                              capture_output=True, check=True).stdout
        (target / name).write_bytes(data)


async def main(args) -> None:
    names = PROCESSES[args.process] if args.process else RESOURCES
    with tempfile.TemporaryDirectory() as tmp:
        if args.dir:
            folder = Path(args.dir)
        else:
            folder = Path(tmp)
            export_from_git(args.ref, folder, names)
            print(f"Files taken from {args.ref}:{FOLDER}")
        client = ZeebeClient(create_channel())
        response = await client.deploy_resource(*[folder / name for name in names])

    print(f"Deployment key {response.key}")
    for item in response.deployments:
        # a dmn file gives a decision and its decision requirements graph
        name = next((getattr(item, field) for field in ("bpmn_process_id", "dmn_decision_id",
                                                        "dmn_decision_requirements_id", "form_id")
                     if getattr(item, field, None)), str(item))
        print(f"  {type(item).__name__:<16} {name:<20} version {getattr(item, 'version', '?')}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("process", nargs="?", choices=["order", "payment", "settlement"], help="deploy only this process")
    parser.add_argument("--ref", default="origin/main", help="git ref to take the files from (default origin/main)")
    parser.add_argument("--dir", help="folder with the files, instead of a git ref")
    asyncio.run(main(parser.parse_args()))
