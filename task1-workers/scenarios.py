"""Run FN1 and FN2 end to end on the cluster, with no clicks in Tasklist.

A scenario starts process_order (E scenarios) or starts process_payment through its message start,
as the FN1 end event does (W scenarios). The script runs the workers of both processes, completes the
user tasks through the Orchestration Cluster REST API, as the customer does in Tasklist, and checks
the end event of each instance. When FN1 does not place the order, it checks that FN2 does not start.

    python deploy.py --ref HEAD     once, so that the cluster has the current models
    python scenarios.py             all scenarios except W5, which takes about 11 minutes
    python scenarios.py W5 E2       the scenarios that you name
    python scenarios.py S1 S4       P07 settlement scenarios run only when you name them
                                    (python deploy.py settlement --ref HEAD first)

For FN1 and FN2, another worker of this repository that runs at the same time can take some of the jobs.
The result is the same, but this script then shows fewer job lines. This is not true for P07: its mock state
is in one process, so stop every other settlement worker before an S scenario.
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
from types import SimpleNamespace

from pyzeebe import ZeebeClient, ZeebeTaskRouter, ZeebeWorker

import handlers
import mock_services as mock
import start
from connection import create_channel, setting

log = logging.getLogger("scenario")

ORDER, PAYMENT = "process_order", "process_payment"
REVIEW, AMEND = "Task_ReviewOrder", "Task_AmendOrder"
DETAILS, RETRY = "UserTask_GivePaymentDetails", "UserTask_RetryOrCancel"
VISA = {"paymentMethod": "pm_card_visa"}
DECLINED = {"paymentMethod": "pm_card_chargeDeclined"}
CONFIRM = {"reviewDecision": "confirm"}
completed: set = set()  # the user tasks that this run completed

# name: (path, start, user task answers in order, expected end event of each process, time limit in seconds)
SCENARIOS = {
    "W1": ("The payment succeeds", "message", [(PAYMENT, DETAILS, VISA)], {PAYMENT: "EndEvent_OrderConfirmed"}, 90),
    "W2": ("Decline, retry, then success", "message",
           [(PAYMENT, DETAILS, DECLINED), (PAYMENT, RETRY, {"retryChoice": "RETRY"}), (PAYMENT, DETAILS, VISA)],
           {PAYMENT: "EndEvent_OrderConfirmed"}, 90),
    "W3": ("Decline, then cancel", "message", [(PAYMENT, DETAILS, DECLINED), (PAYMENT, RETRY, {"retryChoice": "CANCEL"})],
           {PAYMENT: "EndEvent_OrderCancelled"}, 90),
    "W4": ("The payment service is unavailable (P5)", "message",
           [(PAYMENT, DETAILS, {"paymentMethod": "pm_simulate_unavailable"})], {PAYMENT: "EndEvent_OrderCancelled"}, 240),
    "W5": ("The payment service does not answer (P6)", "message",
           [(PAYMENT, DETAILS, {"paymentMethod": "pm_simulate_no_answer"})], {PAYMENT: "EndEvent_OrderCancelled"}, 900),
    "W6": ("Three declines, then the decline limit (P3)", "message",
           [(PAYMENT, DETAILS, DECLINED), (PAYMENT, RETRY, {"retryChoice": "RETRY"}), (PAYMENT, DETAILS, DECLINED),
            (PAYMENT, RETRY, {"retryChoice": "RETRY"}), (PAYMENT, DETAILS, DECLINED)],
           {PAYMENT: "EndEvent_OrderCancelled"}, 120),
    "E1": ("FN1 to FN2: confirm, then pay", "order", [(ORDER, REVIEW, CONFIRM), (PAYMENT, DETAILS, VISA)],
           {ORDER: "End_OrderAwaitingPayment", PAYMENT: "EndEvent_OrderConfirmed"}, 120),
    "E2": ("FN1 to FN2: amend with a substitute, confirm, then pay", "order-unavailable",
           [(ORDER, AMEND, {"amendDecision": "amend", "acceptedSubstitutes": ["P-301"]}), (ORDER, REVIEW, CONFIRM),
            (PAYMENT, DETAILS, VISA)], {ORDER: "End_OrderAwaitingPayment", PAYMENT: "EndEvent_OrderConfirmed"}, 120),
    "E3": ("FN1: cancel at the review, so FN2 does not start", "order", [(ORDER, REVIEW, {"reviewDecision": "cancel"})],
           {ORDER: "End_OrderNotPlaced"}, 90),
    "E4": ("FN1: the only item is unavailable and no substitute is taken", "order-empty",
           [(ORDER, AMEND, {"amendDecision": "amend", "acceptedSubstitutes": []})], {ORDER: "End_NoItemsLeft"}, 90),
}
SLOW = {"W5"}

# P07 settle_producer_payments. not in the default set: each scenario changes the mock settings of this process
SETTLE = "settle_producer_payments"
APPROVE, REVIEW_PAYOUT = "UserTask_ApproveRun", "UserTask_ReviewFailedPayout"
RETRY_PAYOUT = {"retryDecision": "RETRY", "reviewNote": "scenario S4: the bank had a short outage"}
# name: (path, mock settings, user task answers in order, end events that must be reached, time limit in seconds)
SETTLEMENT_SCENARIOS = {
    "S1": ("A normal run: PR-01 paid, PR-02 paid after its bank details, PR-03 carried", {}, [],
           {"EndEvent_ProducersSettled", "EndEvent_ProducerPaid", "EndEvent_BalanceCarried"}, 120),
    "S2": ("A large run, approved", {"MOCK_SETTLEMENT_LARGE_RUN": "1"}, [(APPROVE, {"runDecision": "APPROVE"})],
           {"EndEvent_ProducersSettled", "EndEvent_ProducerPaid"}, 120),
    "S3": ("A large run, stopped", {"MOCK_SETTLEMENT_LARGE_RUN": "1"},
           [(APPROVE, {"runDecision": "STOP", "approvalNote": "scenario S3: the totals do not match DS3"})],
           {"EndEvent_RunStopped"}, 90),
    # failed_once fails attempt 1 of each payout, so PR-01 and PR-02 each go to the review
    "S4": ("A payout fails once, then a retry", {"MOCK_PAYOUT_RESULT": "failed_once"},
           [(REVIEW_PAYOUT, RETRY_PAYOUT), (REVIEW_PAYOUT, RETRY_PAYOUT)],
           {"EndEvent_ProducersSettled", "EndEvent_ProducerPaid"}, 180),
}
SETTLEMENT_SETTINGS = ("MOCK_SETTLEMENT_LARGE_RUN", "MOCK_PAYOUT_RESULT", "MOCK_PAYOUT_SERVICE_DOWN",
                       "MOCK_BANK_DETAILS_REPLY")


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
    for attempt in range(4):
        try:
            raw = urllib.request.urlopen(request, timeout=20).read()
            return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as error:
            if error.code not in (502, 503, 504) or attempt == 3:  # retry only a short outage of the gateway
                raise
        except urllib.error.URLError:
            if attempt == 3:
                raise
        time.sleep(2 * (attempt + 1))


async def call(method: str, path: str, body: dict | None = None) -> dict:
    return await asyncio.to_thread(rest, method, path, body)


async def open_tasks(process: str, element_id: str, instance: str | None = None) -> list:
    query = {"state": "CREATED", "processDefinitionId": process, "elementId": element_id}
    if instance:
        query["processInstanceKey"] = instance
    return (await call("POST", "/v2/user-tasks/search", {"filter": query, "page": {"limit": 100}}))["items"]


async def wait_for_task(process: str, element_id: str, instance: str | None = None, skip: set = frozenset(),
                        timeout: float = 90) -> dict:
    # the search reads the secondary storage, so a new task appears after a short delay, and a
    # completed task can still show as open for a short time. skip holds those tasks
    end = time.time() + timeout
    while time.time() < end:
        items = [i for i in await open_tasks(process, element_id, instance) if i["userTaskKey"] not in skip]
        if items:
            return items[0]
        await asyncio.sleep(2)
    raise TimeoutError(f"no open user task {element_id}")


async def wait_for_end(instance: str, timeout: float) -> tuple[str, set]:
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
            return state, {i["elementId"] for i in found["items"] if i["elementId"].startswith("End")}
        await asyncio.sleep(3)
    return "ACTIVE", set()


async def variable(instance: str, name: str) -> str:
    found = await call("POST", "/v2/variables/search", {"filter": {"processInstanceKey": instance, "name": name}})
    return found["items"][0]["value"] if found["items"] else ""


def start_variables(kind: str) -> dict:
    if kind == "order-empty":
        return {"customerId": start.customer_id(), "basket": [{"productId": "P-202", "quantity": 1}],
                "postcode": "BS16 1QY"}
    return start.order_variables(SimpleNamespace(unavailable=kind == "order-unavailable", no_postcode=False))


async def run(client: ZeebeClient, name: str) -> bool:
    path, kind, answers, ends, timeout = SCENARIOS[name]
    # payment tasks that were open before the start belong to other instances
    skip = {i["userTaskKey"] for i in await open_tasks(PAYMENT, DETAILS)} | completed
    instances = {}
    if kind == "message":
        variables = start.payment_variables()
        await client.publish_message(handlers.HANDOVER_MESSAGE, correlation_key=variables["orderId"], variables=variables)
        log.info("%s %s: %s published for %s", name, path, handlers.HANDOVER_MESSAGE, variables["orderId"])
    else:
        started = await client.run_process(ORDER, variables=start_variables(kind))
        instances[ORDER] = str(started.process_instance_key)
        log.info("%s %s: process_order instance %s started", name, path, instances[ORDER])
    results = {}
    for process, element_id, answer in answers:
        task = await wait_for_task(process, element_id, instance=instances.get(process), skip=skip | completed)
        instances[process] = task["processInstanceKey"]
        completed.add(task["userTaskKey"])
        if element_id == AMEND and answer["acceptedSubstitutes"]:
            results["substitutes carry allergens"] = "allergenInfo" in await variable(instances[ORDER], "substitutes")
        await call("POST", f"/v2/user-tasks/{task['userTaskKey']}/completion", {"variables": answer})
        log.info("%s %s %s: completed %s with %s", name, process, instances[process], task["name"], answer)
    for process, expected in ends.items():
        state, found = await wait_for_end(instances[process], timeout)
        results[f"{process} ended at {expected}"] = state == "COMPLETED" and expected in found
        log.info("%s %s %s: %s, end events %s", name, process, instances[process], state, sorted(found))
    if PAYMENT not in ends:
        await asyncio.sleep(10)  # a placed order would start FN2 within seconds
        started_fn2 = [i for i in await open_tasks(PAYMENT, DETAILS) if i["userTaskKey"] not in skip]
        results["FN2 did not start"] = not started_fn2
    passed = all(results.values())
    log.info("%s: %s (%s)", name, "PASSED" if passed else "FAILED",
             ", ".join(f"{check}: {'yes' if ok else 'NO'}" for check, ok in results.items()))
    return passed


async def run_settlement(client: ZeebeClient, name: str) -> bool:
    path, settings, answers, ends, timeout = SETTLEMENT_SCENARIOS[name]
    saved = {key: os.environ.get(key) for key in SETTLEMENT_SETTINGS}
    try:
        for key in SETTLEMENT_SETTINGS:
            os.environ.pop(key, None)
        os.environ.update(settings)
        mock.reset_settlement()
        started = await client.run_process(SETTLE, variables={})
        instance = str(started.process_instance_key)
        log.info("%s %s: %s instance %s started", name, path, SETTLE, instance)
        for element_id, answer in answers:
            task = await wait_for_task(SETTLE, element_id, instance=instance, skip=completed)
            completed.add(task["userTaskKey"])
            await call("POST", f"/v2/user-tasks/{task['userTaskKey']}/completion", {"variables": answer})
            log.info("%s %s %s: completed %s with %s", name, SETTLE, instance, task["name"], answer)
        state, found = await wait_for_end(instance, timeout)
        log.info("%s %s %s: %s, end events %s", name, SETTLE, instance, state, sorted(found))
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        mock.reset_settlement()
    passed = state == "COMPLETED" and ends <= found
    log.info("%s: %s (expected %s)", name, "PASSED" if passed else "FAILED", ", ".join(sorted(ends)))
    return passed


async def main(names: list) -> int:
    channel = create_channel()
    client = ZeebeClient(channel)
    handlers.set_client(client)
    router = ZeebeTaskRouter()
    router.tasks = list(handlers.router.tasks)  # all job types have the prefix g5-, so only our jobs
    workers = ZeebeWorker(channel, name="desp-g5-scenarios")
    workers.include_router(router)
    working = asyncio.create_task(workers.work())
    results = {name: await (run_settlement if name in SETTLEMENT_SCENARIOS else run)(client, name) for name in names}
    await asyncio.sleep(3)  # let the last jobs finish
    await workers.stop()
    working.cancel()
    await channel.close()
    log.info("summary: %s", ", ".join(f"{n} {'PASSED' if ok else 'FAILED'}" for n, ok in results.items()))
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", metavar="NAME",
                        help=f"scenarios to run: {', '.join(list(SCENARIOS) + list(SETTLEMENT_SCENARIOS))}")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    for noisy in ("pyzeebe", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.ERROR)
    names = parser.parse_args().names or [name for name in SCENARIOS if name not in SLOW]
    if any(name not in SCENARIOS and name not in SETTLEMENT_SCENARIOS for name in names):
        parser.error(f"choose from {', '.join(list(SCENARIOS) + list(SETTLEMENT_SCENARIOS))}")
    raise SystemExit(asyncio.run(main(names)))
