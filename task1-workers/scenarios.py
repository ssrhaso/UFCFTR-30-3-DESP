"""Run FN2 end to end on the cluster, with no clicks in Tasklist.

Each scenario starts process_payment through its message start (the hand-over from FN1, S2),
runs the payment workers, and completes the user tasks through the Orchestration Cluster REST API,
as the customer does in Tasklist. Then it checks the end event of the instance.

    python deploy.py payment --ref HEAD    once, so that the cluster has the current model
    python scenarios.py                    all scenarios
    python scenarios.py W2                 one scenario

Another payment worker that runs at the same time can take some of the jobs. The result is the
same, but this script then shows fewer job lines.
"""

import argparse
import asyncio
import json
import logging
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from pyzeebe import ZeebeClient, ZeebeTaskRouter, ZeebeWorker

import handlers
import start
import worker
from connection import create_channel, setting

log = logging.getLogger("scenario")

DETAILS, RETRY = "UserTask_GivePaymentDetails", "UserTask_RetryOrCancel"
completed: set = set()  # the user tasks that this run completed

# name: (path, user task answers in order, expected end event)
SCENARIOS = {
    "W1": ("The payment succeeds", [(DETAILS, {"paymentMethod": "pm_card_visa"})], "EndEvent_OrderConfirmed"),
    "W2": ("Decline, retry, then success", [(DETAILS, {"paymentMethod": "pm_card_chargeDeclined"}),
                                            (RETRY, {"retryChoice": "RETRY"}),
                                            (DETAILS, {"paymentMethod": "pm_card_visa"})], "EndEvent_OrderConfirmed"),
    "W3": ("Decline, then cancel", [(DETAILS, {"paymentMethod": "pm_card_chargeDeclined"}),
                                    (RETRY, {"retryChoice": "CANCEL"})], "EndEvent_OrderCancelled"),
}


def rest_address() -> str:
    if setting("REST_ADDRESS"):
        return setting("REST_ADDRESS").rstrip("/")
    if os.getenv("ZEEBE_LOCAL", "").strip() == "1":
        return "http://localhost:8080"
    # saas: the grpc address is <cluster id>.<region>.zeebe.camunda.io:443
    cluster_id, region = os.environ["ZEEBE_ADDRESS"].split(":")[0].split(".")[:2]
    return f"https://{region}.zeebe.camunda.io/{cluster_id}"


_token = {"value": None, "expires": 0.0}


def token() -> str | None:
    if os.getenv("ZEEBE_LOCAL", "").strip() == "1":
        return None
    if time.time() > _token["expires"]:
        data = urllib.parse.urlencode({
            "grant_type": "client_credentials", "client_id": setting("CLIENT_ID"),
            "client_secret": setting("CLIENT_SECRET"), "audience": setting("TOKEN_AUDIENCE", "zeebe.camunda.io")}).encode()
        url = setting("AUTHORIZATION_SERVER_URL", "https://login.cloud.camunda.io/oauth/token")
        answer = json.loads(urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=15).read())
        _token.update(value=answer["access_token"], expires=time.time() + answer.get("expires_in", 300) - 30)
    return _token["value"]


def rest(method: str, path: str, body: dict | None = None) -> dict:
    headers = {"Content-Type": "application/json"}
    if token():
        headers["Authorization"] = "Bearer " + token()
    request = urllib.request.Request(rest_address() + path, method=method, headers=headers,
                                     data=json.dumps(body).encode() if body is not None else None)
    raw = urllib.request.urlopen(request, timeout=20).read()
    return json.loads(raw) if raw else {}


async def call(method: str, path: str, body: dict | None = None) -> dict:
    return await asyncio.to_thread(rest, method, path, body)


async def open_tasks(element_id: str, instance: str | None = None) -> list:
    query = {"state": "CREATED", "processDefinitionId": "process_payment", "elementId": element_id}
    if instance:
        query["processInstanceKey"] = instance
    return (await call("POST", "/v2/user-tasks/search", {"filter": query, "page": {"limit": 100}}))["items"]


async def wait_for_task(element_id: str, instance: str | None = None, skip: set = frozenset(),
                        timeout: float = 90) -> dict:
    # the search reads the secondary storage, so a new task appears after a short delay, and a
    # completed task can still show as open for a short time. skip holds those tasks
    end = time.time() + timeout
    while time.time() < end:
        items = [i for i in await open_tasks(element_id, instance) if i["userTaskKey"] not in skip]
        if items:
            return items[0]
        await asyncio.sleep(2)
    raise TimeoutError(f"no open user task {element_id}")


async def wait_for_end(instance: str, timeout: float = 90) -> tuple[str, set]:
    end = time.time() + timeout
    while time.time() < end:
        try:
            state = (await call("GET", f"/v2/process-instances/{instance}")).get("state")
        except urllib.error.HTTPError as error:
            if error.code != 404:  # 404: not in the secondary storage yet
                raise
            state = None
        if state and state != "ACTIVE":
            found = await call("POST", "/v2/element-instances/search",
                               {"filter": {"processInstanceKey": instance}, "page": {"limit": 200}})
            return state, {i["elementId"] for i in found["items"] if i["elementId"].startswith("EndEvent_")}
        await asyncio.sleep(2)
    return "ACTIVE", set()


async def run(client: ZeebeClient, name: str) -> bool:
    path, answers, expected_end = SCENARIOS[name]
    variables = start.payment_variables()
    # tasks that were open before the message belong to other instances
    skip = {i["userTaskKey"] for i in await open_tasks(DETAILS)} | completed
    await client.publish_message(handlers.HANDOVER_MESSAGE, correlation_key=variables["orderId"], variables=variables)
    log.info("%s %s: %s published for %s", name, path, handlers.HANDOVER_MESSAGE, variables["orderId"])
    instance = None
    for element_id, answer in answers:
        task = await wait_for_task(element_id, instance=instance, skip=skip | completed)
        instance = task["processInstanceKey"]
        completed.add(task["userTaskKey"])
        await call("POST", f"/v2/user-tasks/{task['userTaskKey']}/completion", {"variables": answer})
        log.info("%s instance %s: completed %s with %s", name, instance, task["name"], answer)
    state, ends = await wait_for_end(instance)
    passed = state == "COMPLETED" and expected_end in ends
    log.info("%s instance %s: %s, end events %s, %s", name, instance, state, sorted(ends), "PASSED" if passed else "FAILED")
    return passed


async def main(names: list) -> int:
    channel = create_channel()
    client = ZeebeClient(channel)
    handlers.set_client(client)
    router = ZeebeTaskRouter()
    router.tasks = worker.tasks_for("payment")
    payment_worker = ZeebeWorker(channel, name="desp-g5-payment-scenarios")
    payment_worker.include_router(router)
    working = asyncio.create_task(payment_worker.work())
    results = {name: await run(client, name) for name in names}
    await asyncio.sleep(3)  # let the last jobs finish
    await payment_worker.stop()
    working.cancel()
    await channel.close()
    log.info("summary: %s", ", ".join(f"{n} {'PASSED' if ok else 'FAILED'}" for n, ok in results.items()))
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", metavar="NAME", help=f"scenarios to run: {', '.join(SCENARIOS)} (default all)")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    for noisy in ("pyzeebe", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.ERROR)
    names = parser.parse_args().names or list(SCENARIOS)
    if any(name not in SCENARIOS for name in names):
        parser.error(f"choose from {', '.join(SCENARIOS)}")
    raise SystemExit(asyncio.run(main(names)))
