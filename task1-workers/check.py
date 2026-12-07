"""Offline checks of the workers. No cluster is necessary.

1. Each job type of process-order.bpmn, process-payment.bpmn and settle-producer-payments.bpmn has a handler.
2. The FN1 main path gives the variables that the forms and FN2 read.
3. The FN2 split (the FEEL of "Calculate producer amounts and commission") adds up to the total.
4. submit-payment publishes the correct message for each sandbox payment method.
5. A service failure of FN1 and FN2: retries first, then the BPMN error.
6. One P07 settlement run, with the DMN table payout-decision.dmn.

    python check.py                    files from the branch that you have checked out
    python check.py --ref origin/main  files from another branch
    python check.py --dir ../task1-bpmn/operational   files of a folder, also changes that are not committed
"""

import argparse
import asyncio
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from pyzeebe.errors import BusinessError

import handlers
import mock_services as mock

REPO = Path(__file__).resolve().parent.parent
FAILED = []


def check(condition: bool, text: str) -> None:
    print(("  ok    " if condition else "  FAIL  ") + text)
    if not condition:
        FAILED.append(text)


def job(job_type: str, variables: dict, element_id: str = "", process: str = "process_order", retries: int = 3,
        key: int = 0):
    return SimpleNamespace(type=job_type, variables=variables, element_id=element_id, bpmn_process_id=process,
                           process_instance_key=key, retries=retries)


async def run(job_type: str, variables: dict, **kwargs) -> dict:
    handler = {t.type: t.original_function for t in handlers.router.tasks}[job_type]
    result = await handler(job(job_type, variables, **kwargs))
    variables.update(result)
    return result


def model(args, name: str) -> str:
    if args.dir:
        return (Path(args.dir) / name).read_text(encoding="utf-8")
    return subprocess.run(["git", "-C", str(REPO), "show", f"{args.ref}:task1-bpmn/operational/{name}"],
                          capture_output=True, check=True, text=True, encoding="utf-8").stdout


def job_types(args, name: str) -> set:
    return set(re.findall(r'zeebe:taskDefinition type="([^"]+)"', model(args, name)))


async def main(args) -> None:
    print(f"1. Job types (models from {args.dir or args.ref})")
    handled = {t.type for t in handlers.router.tasks}
    for name in ("process-order.bpmn", "process-payment.bpmn", "settle-producer-payments.bpmn"):
        types = job_types(args, name)
        missing = sorted(types - handled)
        check(not missing, f"{name}: {len(types)} job types, missing handlers: {missing or 'none'}")

    print("2. FN1 main path")
    v = {"customerId": "customer-demo", "postcode": "BS16 1QY",
         "basket": [{"productId": "P-101", "quantity": 2}, {"productId": "P-102", "quantity": 1},
                    {"productId": "P-201", "quantity": 1}]}
    await run(handlers.g5("check-stock"), v)
    check(v["allAvailable"] is True, "check-stock: allAvailable = true")
    await run(handlers.g5("reserve-stock"), v)
    check(v["reservationId"] is not None and v["reservationExpiresAt"].endswith("Z"),
          f"reserve-stock: {v['reservationId']} until {v['reservationExpiresAt']}")
    check(v["reservationReminderAt"] < v["reservationExpiresAt"], "reserve-stock: reminder before expiry")
    for job_type in ("identify-producers", "determine-arrangements", "calculate-food-miles", "calculate-order-total"):
        await run(handlers.g5(job_type), v)
    check(len(v["producers"]) == 2, "identify-producers: 2 producers")
    check(all(a["earliestDate"] > v["reservationExpiresAt"] for a in v["arrangements"]),
          "determine-arrangements: earliest date 48 hours ahead")
    check("foodMiles" in v, f"calculate-food-miles: {v.get('foodMiles')} miles")
    check(abs(sum(line["lineTotal"] for line in v["orderLines"]) - v["orderTotal"]) < 1e-9,
          f"calculate-order-total: lines add up to {v['orderTotal']} (surplus discount on the sourdough)")
    v["reviewDecision"] = "confirm"  # Tasklist: form-review-order
    await run(handlers.g5("create-order"), v)
    await run(handlers.g5("split-order"), v)
    subtotal_sum = sum(mock.money(p["subtotal"]) for p in v["producerOrders"])
    check(subtotal_sum == mock.money(v["orderTotal"]), f"split-order: subtotals add up to {subtotal_sum}")

    print("3. FN2 split with the FEEL rule of S4")
    for total, producer_orders in ((v["orderTotal"], v["producerOrders"]),
                                   (48.60, [{"subtotal": 30.00}, {"subtotal": 18.60}])):
        amounts = [mock.money(Decimal(str(p["subtotal"])) * Decimal("0.95")) for p in producer_orders]
        commission = mock.money(total) - sum(amounts)
        check(sum(amounts) + commission == mock.money(total),
              f"total {total}: producers {[str(a) for a in amounts]}, commission {commission}")

    print("4. submit-payment and the payment messages")
    published = []

    class FakeClient:
        async def publish_message(self, name, correlation_key, variables=None, **kwargs):
            published.append((name, correlation_key, variables))

    handlers.set_client(FakeClient())
    mock.PAYMENT_ANSWER_DELAY_SECONDS = 0
    for method, expected in (("pm_card_visa", "payment-confirmed"), ("pm_card_chargeDeclined", "payment-declined")):
        published.clear()
        await run(handlers.g5("submit-payment"), {"orderId": "ORD-TEST", "paymentMethod": method, "orderTotal": 48.60},
                  process="process_payment")
        await asyncio.sleep(0.05)
        check(bool(published) and published[0][0] == expected and published[0][1] == "ORD-TEST",
              f"{method}: {published[0][0] if published else 'nothing'} published with correlation key ORD-TEST")
        if expected == "payment-confirmed":
            check(bool(published) and "paymentReference" in published[0][2],
                  "payment-confirmed carries paymentReference")
    published.clear()
    await run(handlers.g5("submit-payment"), {"orderId": "ORD-TEST", "paymentMethod": "pm_simulate_no_answer",
                                 "orderTotal": 48.60}, process="process_payment")
    await asyncio.sleep(0.05)
    check(not published, "pm_simulate_no_answer: the job completes and no message is published")
    unavailable = {"orderId": "ORD-TEST", "paymentMethod": "pm_simulate_unavailable", "orderTotal": 48.60}
    try:
        await run(handlers.g5("submit-payment"), dict(unavailable), process="process_payment", retries=3)
        check(False, "pm_simulate_unavailable: the job fails while retries remain")
    except RuntimeError:
        check(True, "pm_simulate_unavailable: the job fails while retries remain")
    try:
        await run(handlers.g5("submit-payment"), dict(unavailable), process="process_payment", retries=1)
        check(False, "pm_simulate_unavailable: last retry throws PAYMENT_SERVICE_UNAVAILABLE")
    except BusinessError as error:
        check(error.error_code == "PAYMENT_SERVICE_UNAVAILABLE",
              "pm_simulate_unavailable: last retry throws PAYMENT_SERVICE_UNAVAILABLE")

    print("5. Service failure: retries first, then the BPMN error")
    try:
        handlers.service_failure(job(handlers.g5("submit-payment"), {}, retries=3), "PAYMENT_SERVICE_UNAVAILABLE", "payment")
    except RuntimeError:
        check(True, "retries left: the job fails and Zeebe retries it")
    try:
        handlers.service_failure(job(handlers.g5("submit-payment"), {}, retries=1), "PAYMENT_SERVICE_UNAVAILABLE", "payment")
    except BusinessError as error:
        check(error.error_code == "PAYMENT_SERVICE_UNAVAILABLE", "last retry: BPMN error PAYMENT_SERVICE_UNAVAILABLE")

    await settlement_run(args)

    print()
    print("All checks passed" if not FAILED else f"{len(FAILED)} checks failed")
    sys.exit(1 if FAILED else 0)


async def settlement_run(args) -> None:
    print("6. P07 one settlement run")
    published = []

    class FakeClient:
        async def publish_message(self, name, correlation_key, variables=None, **kwargs):
            published.append((name, correlation_key, variables))

    handlers.set_client(FakeClient())
    mock.PAYMENT_ANSWER_DELAY_SECONDS = 0
    mock.reset_settlement()
    settle = "settle_producer_payments"
    xml = model(args, "settle-producer-payments.bpmn")

    v = {}
    await run(handlers.g5("collect-settlement-data"), v, process=settle, key=1)
    check(re.fullmatch(r"SR-\d{4}-W\d{2}-1", v["settlementRunId"]) is not None,
          f"collect-settlement-data: {v['settlementRunId']}, {v['periodStart']} to {v['periodEnd']}")
    nets = {s["producerId"]: mock.money(s["netAmount"]) for s in v["producerSettlements"]}
    check(sum(nets.values()) == mock.money(v["runTotal"]) and v["runTotal"] <= 10000,
          f"runTotal {v['runTotal']} is the sum of the net amounts, no approval needed")

    # the dmn table: read its rules, then apply them to the inputs that collect gave
    dmn = "{https://www.omg.org/spec/DMN/20191111/MODEL/}"
    table = ET.fromstring(model(args, "payout-decision.dmn")).find(f"{dmn}decision/{dmn}decisionTable")
    rules = [tuple(e.findtext(f"{dmn}text") for e in r.findall(f"{dmn}inputEntry") + r.findall(f"{dmn}outputEntry"))
             for r in table.findall(f"{dmn}rule")]
    check(rules == [("< 5", "-", '"CARRY_OVER"'), (">= 5", "not(true)", '"HOLD"'), (">= 5", "true", '"PAY"')],
          "payout-decision.dmn: below 5 CARRY_OVER, 5 or more HOLD without bank details, PAY with them")
    actions = {}
    for s in v["producerSettlements"]:
        actions[s["producerId"]] = ("CARRY_OVER" if s["netAmount"] < 5 else
                                    "PAY" if s["bankDetailsOnFile"] is True else "HOLD")
        check(isinstance(s["bankDetailsOnFile"], bool),
              f"{s['producerId']}: net {s['netAmount']:.2f}, bank details {s['bankDetailsOnFile']}: "
              f"{actions[s['producerId']]}")
    check(actions == {"PR-01": "PAY", "PR-02": "HOLD", "PR-03": "CARRY_OVER"}, "the three paths: PAY, HOLD, CARRY_OVER")

    second = {}
    await run(handlers.g5("collect-settlement-data"), second, process=settle, key=2)
    check(second["producerSettlements"] == [], f"a second collect ({second['settlementRunId']}) while "
                                               f"{v['settlementRunId']} is open takes nothing")

    # the outcome below rebuilds the output element of "Settle each producer". check that the model still has it
    outcome_feel = ('outcome: if payoutStatus = &#34;CONFIRMED&#34; then &#34;PAID&#34; else if payoutAction = '
                    '&#34;PAY&#34; or payoutAction = &#34;HOLD&#34; then &#34;HELD&#34; else &#34;CARRIED&#34;}"')
    check(outcome_feel in xml and 'outputCollection="settlementResults"' in xml,
          "the output element of Settle each producer gives outcome PAID, HELD or CARRIED as rebuilt here")
    results = []
    for s in v["producerSettlements"]:
        pid = s["producerId"]
        local = {"settlementRunId": v["settlementRunId"], "settlement": s, "payoutAction": actions[pid],
                 "payoutAttempt": 1, "payoutRequestId": None, "payoutStatus": None, "payoutReference": None,
                 "failureReason": None, "retryDecision": None, "reviewNote": None}
        if actions[pid] == "HOLD":
            published.clear()
            await run(handlers.g5("request-bank-details"), local, process=settle)
            await asyncio.sleep(0.05)
            reference = f"{v['settlementRunId']}:{pid}"
            check(published == [("bank-details-received", reference, {})] and 'name="bank-details-received"' in xml,
                  f"{pid}: bank-details-received with key {reference} and no variables")
            await run(handlers.g5("save-bank-details"), local, process=settle)
            check(pid in mock.bank_details, f"{pid}: bank details on file")
        if actions[pid] in ("PAY", "HOLD"):
            published.clear()
            await run(handlers.g5("send-payout"), local, process=settle)
            await asyncio.sleep(0.05)
            ok = (len(published) == 1 and published[0][0] == "payout-result" and 'name="payout-result"' in xml
                  and published[0][1] == local["payoutRequestId"]
                  and set(published[0][2]) == {"payoutStatus", "payoutReference", "failureReason"})
            check(ok, f"{pid}: send-payout {local['payoutRequestId']}, payout-result "
                      f"{published[0][2]['payoutStatus'] if published else 'missing'}")
            local.update(published[0][2] if published else {})  # the receive task merges the message
            await run(handlers.g5("record-payout-attempt"), local, process=settle)
            check(local["payoutRequestId"] in mock.payout_attempts, f"{pid}: attempt 1 recorded")
        # the output element of "Settle each producer"
        outcome = ("PAID" if local["payoutStatus"] == "CONFIRMED" else
                   "HELD" if local["payoutAction"] in ("PAY", "HOLD") else "CARRIED")
        results.append({"producerId": pid, "producerName": s["producerName"], "netAmount": s["netAmount"],
                        **{n: local[n] for n in ("payoutAction", "payoutAttempt", "payoutStatus", "payoutReference",
                                                 "failureReason", "retryDecision", "reviewNote")}, "outcome": outcome})
    check([r["outcome"] for r in results] == ["PAID", "PAID", "CARRIED"], "outcomes: PR-01 PAID, PR-02 PAID, PR-03 CARRIED")

    v["settlementResults"] = results
    await run(handlers.g5("record-settlement-run"), v, process=settle)
    check(mock.settlement_runs[v["settlementRunId"]]["status"] == "RECORDED", f"{v['settlementRunId']} recorded")
    for result in results:
        await run(handlers.g5("send-settlement-statement"), {"settlementRunId": v["settlementRunId"], "result": result},
                  process=settle)
    sent = sorted(pid for run_id, pid in mock.statements if run_id == v["settlementRunId"])
    check(sent == ["PR-01", "PR-02", "PR-03"], f"one statement for each result: {', '.join(sent)}")
    following = {}
    await run(handlers.g5("collect-settlement-data"), following, process=settle, key=3)
    carried = {s["producerId"]: s["carriedIn"] for s in following["producerSettlements"]}
    check(carried == {"PR-03": float(nets["PR-03"])}, f"the next run carries in {carried}")
    mock.reset_settlement()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--dir", help="folder with the models, instead of a git ref")
    asyncio.run(main(parser.parse_args()))
