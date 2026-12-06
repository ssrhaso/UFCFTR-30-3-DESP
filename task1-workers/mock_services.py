"""Mock external services for the Task 1 job workers.

The stock service, the postcode distance service, the payment service, the
notification service and the settlement side of P07 (DS3, the bank details and the
payout service) are simulated here. No real service is called and no card
data is used (NFR03).
"""

import hashlib
import os
import uuid
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from dotenv import load_dotenv

load_dotenv()

# mock catalogue: productId -> product. "stock" is the quantity the stock service reports.
# "allergens" lists the allergens that the producer declares (FR02, DS1)
CATALOGUE = {
    "P-101": {"productName": "Organic carrots (1 kg)", "producerId": "PR-01", "producerName": "Valley Farm",
              "unitPrice": 2.40, "stock": 40, "surplus": False, "category": "carrots",
              "allergens": []},
    "P-102": {"productName": "Free-range eggs (6)", "producerId": "PR-01", "producerName": "Valley Farm",
              "unitPrice": 3.20, "stock": 25, "surplus": False, "category": "eggs",
              "allergens": ["eggs"]},
    "P-201": {"productName": "Sourdough loaf", "producerId": "PR-02", "producerName": "Harbourside Bakery",
              "unitPrice": 4.50, "stock": 12, "surplus": True, "category": "bread",
              "allergens": ["gluten (wheat)"]},
    "P-202": {"productName": "Rye loaf", "producerId": "PR-02", "producerName": "Harbourside Bakery",
              "unitPrice": 4.20, "stock": 0, "surplus": False, "category": "rye",
              "allergens": ["gluten (rye, wheat)"]},
    "P-301": {"productName": "Dark rye loaf", "producerId": "PR-03", "producerName": "Mill Lane Bakery",
              "unitPrice": 3.90, "stock": 20, "surplus": False, "category": "rye",
              "allergens": ["gluten (rye)", "sesame"]},
}

SURPLUS_DISCOUNT = Decimal("0.10")  # mock rate for R15
HOLD_MINUTES = int(os.getenv("HOLD_MINUTES", "15"))
REMINDER_MINUTES_BEFORE = int(os.getenv("REMINDER_MINUTES_BEFORE", "5"))
ARRANGEMENT_LEAD_HOURS = 48  # NFR07
PAYMENT_ANSWER_DELAY_SECONDS = float(os.getenv("PAYMENT_ANSWER_DELAY_SECONDS", "3"))

# sandbox payment method ids from the form payment-details (process-payment.md, section 8)
PAYMENT_RESULTS = {"pm_card_visa": "confirmed", "pm_card_chargeDeclined": "declined",
                   "pm_simulate_unavailable": "unavailable", "pm_simulate_no_answer": "no_answer"}


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in ("1", "true", "yes", "down")


# stock service

def stock_service_down() -> bool:
    return flag("MOCK_STOCK_SERVICE_DOWN")


def check_lines(basket: list) -> list:
    """Return the unavailable lines of the basket."""
    unavailable = []
    for line in basket:
        product = CATALOGUE[line["productId"]]
        if product["stock"] < line["quantity"]:
            unavailable.append({
                "productId": line["productId"],
                "productName": product["productName"],
                "producerName": product["producerName"],
                "requestedQuantity": line["quantity"],
                "availableQuantity": product["stock"],
            })
    return unavailable


def taken_lines(basket: list) -> list:
    """Return the lines that another customer took after the stock check (MOCK_STOCK_TAKEN)."""
    taken = {pid.strip() for pid in os.getenv("MOCK_STOCK_TAKEN", "").split(",") if pid.strip()}
    return [{"productId": line["productId"], "productName": CATALOGUE[line["productId"]]["productName"],
             "producerName": CATALOGUE[line["productId"]]["producerName"],
             "requestedQuantity": line["quantity"], "availableQuantity": 0}
            for line in basket if line["productId"] in taken]


def substitutes_for(unavailable: list) -> list:
    found = []
    for item in unavailable:
        wanted = CATALOGUE[item["productId"]]
        for product_id, product in CATALOGUE.items():
            if (product["category"] == wanted["category"] and product["producerId"] != wanted["producerId"]
                    and product["stock"] >= item["requestedQuantity"]):
                found.append({"productId": product_id, "productName": product["productName"],
                              "producerName": product["producerName"], "unitPrice": product["unitPrice"],
                              "allergenInfo": allergen_info(product),
                              "replaces": item["productId"], "quantity": item["requestedQuantity"]})
    return found


def allergen_info(product: dict) -> str:
    # the customer must see the allergens of a substitute before accepting it (LP10)
    return "Allergens: " + (", ".join(product["allergens"]) or "none")


def amend_basket(basket: list, unavailable: list, substitutes: list, accepted: list) -> list:
    """Remove the unavailable lines and add the substitutes that the customer accepted."""
    removed = {item["productId"] for item in unavailable}
    amended = [line for line in basket if line["productId"] not in removed]
    for sub in substitutes:
        if sub["productId"] in accepted:
            amended.append({"productId": sub["productId"], "quantity": sub["quantity"]})
    return amended


# postcode distance service

def food_miles(postcode: str, producer_ids: list) -> float:
    total = 0
    for producer_id in producer_ids:
        digest = hashlib.sha256(f"{postcode}|{producer_id}".encode()).digest()
        total += 3 + digest[0] % 25  # 3 to 27 miles for each producer
    return float(total)


# payment service

def payment_service_down() -> bool:
    return flag("MOCK_PAYMENT_SERVICE_DOWN")


def payment_result(payment_method: str) -> str:
    return PAYMENT_RESULTS.get(payment_method, "declined")


# notification service and stock update

def notification_fails_for(producer_id: str) -> bool:
    return producer_id and producer_id == os.getenv("MOCK_FAIL_NOTIFY_PRODUCER", "").strip()


def stock_update_fails() -> bool:
    return flag("MOCK_STOCK_UPDATE_FAILS")


# settlement side of P07 Settle producer payments (settle-producer-payments.md, sections 6 and 8).
# DS3 holds the payments that FN2 recorded, the refunds and the balances that earlier runs carried or held.
# each of them is an item with the producer, its amounts and the mark of the run that took it (NFR14).
# the mock has no dates on its records, so a run takes every item that is not yet settled

PRODUCER_SHARE = Decimal("0.95")  # S4: a producer gets 95% of its subtotal, the rest is the commission
PRODUCER_NAMES = {p["producerId"]: p["producerName"] for p in CATALOGUE.values()}
SEED_ORDERS = [("ORD-W1", [("PR-01", "30.00"), ("PR-02", "18.60")]),
               ("ORD-W2", [("PR-01", "12.40"), ("PR-03", "3.90")])]
LARGE_ORDER = ("ORD-W3", [("PR-01", "11000.00")])  # MOCK_SETTLEMENT_LARGE_RUN: the run needs the approval
SEED_REFUNDS = [("RF-W1", "ORD-W1", "PR-01", "2.00")]  # R19
SEED_BANK_DETAILS = ("PR-01", "PR-03")  # PR-02 has none, so the run asks for them
PAYOUT_RESULTS = ("confirmed", "failed", "failed_once", "no_answer", "pending")
SETTLEMENT_MESSAGE_TTL_MS = 3600000  # 1 hour, as the timer "No answer in 1 hour"

payment_records: list = []  # FN2 shape: orderId, paymentReference, orderTotal, producerOrders, paymentSplit
settlement_items: list = []
bank_details: dict = {}  # producerId -> reference to the details in the marketplace, never an account number (NFR01)
bank_details_requests: dict = {}  # settlementRunId:producerId -> request
payouts: dict = {}  # idempotency key (settlementRunId, producerId, payoutAttempt) -> payout
payout_attempts: dict = {}  # payoutRequestId -> the record of the attempt (NFR08)
settlement_runs: dict = {}  # settlementRunId -> summary of the run
statements: dict = {}  # (settlementRunId, producerId) -> statement (M10)


def payment_split(producer_orders: list, order_total) -> dict:
    """The FEEL of "Calculate producer amounts and commission" in FN2."""
    amounts = [{"producerOrderId": p["producerOrderId"], "producerId": p["producerId"],
                "amount": money(Decimal(str(p["subtotal"])) * PRODUCER_SHARE)} for p in producer_orders]
    return {"producerAmounts": amounts, "commission": money(order_total) - sum(a["amount"] for a in amounts)}


def payment_record(order_id: str, lines: list) -> dict:
    producer_orders = [{"producerOrderId": f"{order_id}-P{n}", "producerId": pid, "subtotal": money(subtotal)}
                       for n, (pid, subtotal) in enumerate(lines, start=1)]
    total = sum(p["subtotal"] for p in producer_orders)
    return {"orderId": order_id, "paymentReference": f"pi_mock-{order_id}", "orderTotal": total,
            "producerOrders": producer_orders, "paymentSplit": payment_split(producer_orders, total)}


def _item(item_id: str, kind: str, producer_id: str, gross=0, commission=0, refund=0, carried=0) -> dict:
    return {"itemId": item_id, "kind": kind, "producerId": producer_id, "gross": money(gross),
            "commission": money(commission), "refund": money(refund), "carried": money(carried),
            "mark": None, "settled": False}


def _net(item: dict) -> Decimal:
    return item["gross"] - item["commission"] - item["refund"] + item["carried"]


def add_payment_record(order_id: str, lines: list) -> dict:
    """Store a confirmed FN2 payment in DS3, as g5-record-payment would, with one item for each producer."""
    record = payment_record(order_id, lines)
    payment_records.append(record)
    amounts = {a["producerOrderId"]: a["amount"] for a in record["paymentSplit"]["producerAmounts"]}
    for p in record["producerOrders"]:
        settlement_items.append(_item(p["producerOrderId"], "payment", p["producerId"], gross=p["subtotal"],
                                      commission=p["subtotal"] - amounts[p["producerOrderId"]]))
    return record


def reset_settlement() -> None:
    """Restore the seed of the settlement side. The tests and the scenarios call this."""
    orders = SEED_ORDERS + ([LARGE_ORDER] if flag("MOCK_SETTLEMENT_LARGE_RUN") else [])
    payment_records.clear()
    settlement_items.clear()
    for order_id, lines in orders:
        add_payment_record(order_id, lines)
    for refund_id, _order_id, producer_id, amount in SEED_REFUNDS:
        settlement_items.append(_item(refund_id, "refund", producer_id, refund=amount))
    for store in (bank_details, bank_details_requests, payouts, payout_attempts, settlement_runs, statements):
        store.clear()
    bank_details.update({pid: f"BANK-REF-{pid}" for pid in SEED_BANK_DETAILS})


def settlement_period(today=None) -> tuple:
    """The previous Monday to Sunday (DR1)."""
    today = today or now().date()
    monday = today - timedelta(days=today.weekday())
    return monday - timedelta(days=7), monday - timedelta(days=1)


def new_run_id(period_start, instance_key) -> str:
    # the process instance key makes the id unique on the cluster, also after a new start of the worker.
    # the id is part of the message ids, the correlation key of the bank details and the payout idempotency key
    year, week, _ = period_start.isocalendar()
    return f"SR-{year}-W{week:02d}-{instance_key}"


def collect_settlement(instance_key, today=None) -> dict:
    """Take each item that no run has marked, and mark it with the new run (NFR14)."""
    for run in settlement_runs.values():
        if run["instanceKey"] == instance_key:
            return run  # a job retry of the same instance gets the same run, not a second one
    start, end = settlement_period(today)
    run_id = new_run_id(start, instance_key)
    producers = {}
    for item in settlement_items:
        if item["settled"] or item["mark"] is not None:
            continue  # settled, or taken by a run that is still open
        item["mark"] = run_id
        totals = producers.setdefault(item["producerId"], {"gross": money(0), "commission": money(0),
                                                           "refund": money(0), "carried": money(0), "items": []})
        for field in ("gross", "commission", "refund", "carried"):
            totals[field] += item[field]
        totals["items"].append(item["itemId"])
    settlements = []
    for pid in sorted(producers):
        t = producers[pid]
        settlements.append({"producerId": pid, "producerName": PRODUCER_NAMES.get(pid, pid),
                            "grossAmount": t["gross"], "commission": t["commission"], "refunds": t["refund"],
                            "carriedIn": t["carried"],
                            "netAmount": t["gross"] - t["commission"] - t["refund"] + t["carried"],
                            "bankDetailsOnFile": pid in bank_details, "items": t["items"]})
    run = {"settlementRunId": run_id, "instanceKey": instance_key, "periodStart": start.isoformat(),
           "periodEnd": end.isoformat(), "status": "OPEN", "producerSettlements": settlements,
           "runTotal": sum((s["netAmount"] for s in settlements), money(0)), "results": [], "note": None}
    settlement_runs[run_id] = run
    return run


def release_settlement(run_id: str, note: str | None = None) -> int:
    """Remove the mark of a stopped run, so that the next run collects the items again."""
    released = 0
    for item in settlement_items:
        if item["mark"] == run_id and not item["settled"]:
            item["mark"] = None
            released += 1
    if run_id in settlement_runs:  # an unknown run holds no mark here, so the release changes nothing
        settlement_runs[run_id].update(status="STOPPED", note=note)
    return released


def record_settlement_run(run_id: str, results: list) -> dict:
    """Write the summary of the run. Settle what was paid, and keep the rest as a balance for the next run."""
    run = settlement_runs.get(run_id)
    marked = [item for item in settlement_items if item["mark"] == run_id]
    if run is None or (results and not marked):
        # a run that this worker did not collect: settling or carrying anything would pay a week twice.
        # a plain exception fails the job, and after the retries Operate shows an incident
        raise RuntimeError(f"settlement run {run_id} was not collected by this worker")
    if run["status"] == "RECORDED":
        return run  # a job retry writes nothing twice
    for result in results:
        pid = result["producerId"]
        items = [item for item in marked if item["producerId"] == pid and not item["settled"]]
        for item in items:
            item["settled"] = True
        if items and result.get("outcome") != "PAID":
            # the model says that this step removes the mark of a carried or held balance. the mock settles the
            # items and adds one new balance with no mark and the same net amount, which the next run reads as
            # carriedIn. the next run pays the same amount either way, and the statement keeps its items
            amount = sum((_net(item) for item in items), money(0))
            settlement_items.append(_item(f"BAL-{run_id}-{pid}", "balance", pid, carried=amount))
    run.update(status="RECORDED", results=list(results), recordedAt=iso(now()))
    return run


# bank details: the producer enters them in the marketplace, and the reply carries only a reference (NFR01)

def bank_details_reply() -> bool:
    return os.getenv("MOCK_BANK_DETAILS_REPLY", "").strip().lower() != "none"


def request_bank_details(run_id: str, producer_id: str) -> str:
    reference = f"{run_id}:{producer_id}"
    replies = bank_details_reply()
    bank_details_requests[reference] = {"reference": reference, "producerId": producer_id, "requestedAt": iso(now()),
                                        "details": f"BANK-REF-{producer_id}" if replies else None}
    return reference


def save_bank_details(run_id: str, producer_id: str) -> str:
    request = bank_details_requests.get(f"{run_id}:{producer_id}") or {}
    # without a request in this process (another worker sent it), the details are in the marketplace anyway
    bank_details[producer_id] = request.get("details") or f"BANK-REF-{producer_id}"
    return bank_details[producer_id]


# payout service (E01, NFR02). MOCK_PAYOUT_RESULT chooses the result

def payout_service_down() -> bool:
    return flag("MOCK_PAYOUT_SERVICE_DOWN")


def payout_result(attempt: int) -> str:
    result = os.getenv("MOCK_PAYOUT_RESULT", "").strip().lower() or "confirmed"
    if result not in PAYOUT_RESULTS:
        raise ValueError(f"MOCK_PAYOUT_RESULT must be one of {', '.join(PAYOUT_RESULTS)}")
    if result == "failed_once":
        return "failed" if attempt == 1 else "confirmed"
    return result


def send_payout(run_id: str, producer_id: str, attempt: int, amount) -> tuple:
    """Return the payout of the idempotency key, and whether it is new. The same key never pays twice."""
    key = (run_id, producer_id, attempt)
    if key in payouts:
        return payouts[key], False
    result = payout_result(attempt)
    payout = {"payoutRequestId": new_id("PO"), "key": key, "amount": money(amount), "result": result,
              "answers": result in ("confirmed", "failed"), "scheduled": False, "checks": 0,
              "payoutStatus": "CONFIRMED" if result != "failed" else "FAILED",
              "payoutReference": new_id("po_mock") if result != "failed" else None,
              "failureReason": "account_closed" if result == "failed" else None}
    payouts[key] = payout
    return payout, True


def payout_message(payout: dict) -> dict:
    """The variables of the message payout-result."""
    return {name: payout[name] for name in ("payoutStatus", "payoutReference", "failureReason")}


def check_payout(request_id: str | None) -> dict:
    payout = next((p for p in payouts.values() if p["payoutRequestId"] == request_id), None)
    if payout is None:
        return {"payoutStatus": "FAILED", "payoutReference": None, "failureReason": "unknown_request"}
    payout["checks"] += 1
    if payout["result"] == "pending" and payout["checks"] == 1:
        return {"payoutStatus": "PENDING", "payoutReference": None, "failureReason": None}
    return payout_message(payout)


def record_payout_attempt(attempt: dict) -> None:
    payout_attempts[attempt["payoutRequestId"]] = dict(attempt, recordedAt=iso(now()))


def send_statement(run_id: str, result: dict) -> dict:
    """One statement for each producer of the run (M10), from the recorded run in DS3."""
    run = settlement_runs.get(run_id)
    if run is None:
        # a statement with no recorded amounts would mislead the producer, so the job fails instead
        raise RuntimeError(f"settlement run {run_id} was not collected by this worker")
    settlement = next((s for s in run["producerSettlements"] if s["producerId"] == result["producerId"]), {})
    statement = {"settlementRunId": run_id, "producerId": result["producerId"],
                 "producerName": result.get("producerName"), "periodStart": run.get("periodStart"),
                 "periodEnd": run.get("periodEnd"), "items": settlement.get("items", []),
                 "grossAmount": settlement.get("grossAmount"), "commission": settlement.get("commission"),
                 "refunds": settlement.get("refunds"), "carriedIn": settlement.get("carriedIn"),
                 "netAmount": result.get("netAmount"), "outcome": result.get("outcome"),
                 "payoutReference": result.get("payoutReference")}
    statements[(run_id, result["producerId"])] = statement
    return statement


reset_settlement()
