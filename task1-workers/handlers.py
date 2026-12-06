"""Job workers for FN1 Process order (process_order), FN2 Process payment (process_payment)
and P07 Settle producer payments (settle_producer_payments).

The job types and the variable names come from task1-bpmn/operational/process-order.md
(section 8), process-payment.md (section 8) and settle-producer-payments.md (sections 6 and 8).

Do not add "from __future__ import annotations" to this file: pyzeebe finds the Job
parameter by its annotation object.
"""

import asyncio
import logging
from collections import OrderedDict

from pyzeebe import Job, ZeebeClient, ZeebeTaskRouter
from pyzeebe.errors import BusinessError, MessageAlreadyExistsError

import mock_services as mock

router = ZeebeTaskRouter()
log = logging.getLogger("workers")

# all groups of the module share one cluster, and other groups use the same job type names
# (check-stock, submit-payment). each job type has the group prefix, so no other worker takes it
PREFIX = "g5-"


def g5(job_type: str) -> str:
    return PREFIX + job_type


# the job types of each process. release-stock and notify-customer are in both, and the fn1 end event
# runs the hand-over g5-start-payment
FN1_JOB_TYPES = {g5(t) for t in ("check-stock", "reserve-stock", "find-substitutes", "identify-producers",
                                 "determine-arrangements", "calculate-food-miles", "calculate-order-total",
                                 "create-order", "split-order", "release-stock", "notify-customer", "start-payment")}
FN2_JOB_TYPES = {g5(t) for t in ("submit-payment", "refund-payment", "confirm-order", "update-stock",
                                 "record-stock-discrepancy", "notify-producer", "record-failed-notification",
                                 "record-payment", "release-stock", "notify-customer", "cancel-order")}
P07_JOB_TYPES = {g5(t) for t in ("collect-settlement-data", "release-settlement-balances", "request-bank-details",
                                 "save-bank-details", "send-payout", "check-payout-status", "record-payout-attempt",
                                 "record-settlement-run", "send-settlement-statement")}

_client: ZeebeClient | None = None
_background: set = set()
payment_attempts: list = []  # record of each payment attempt (NFR08)
_stock_taken: dict = {}  # process instance key -> lines taken between check-stock and reserve-stock


def set_client(client) -> None:
    global _client
    _client = client


def info(job: Job, text: str) -> None:
    log.info("%-15s %s | %-26s %s", job.bpmn_process_id, job.process_instance_key, job.type, text)


def service_failure(job: Job, error_code: str, service: str) -> None:
    """Fail the job while retries remain, then throw the BPMN error of the model."""
    if job.retries > 1:
        info(job, f"{service} unavailable, {job.retries - 1} retries left")
        raise RuntimeError(f"mock {service} unavailable")
    info(job, f"{service} unavailable after the retries, BPMN error {error_code}")
    raise BusinessError(error_code)


# FN1 Process order

@router.task(task_type=g5("check-stock"))
async def check_stock(job: Job) -> dict:
    v = job.variables
    if mock.stock_service_down():
        service_failure(job, "STOCK_SERVICE_UNAVAILABLE", "stock service")
    basket = v.get("basket") or []
    result = {}
    if v.get("amendDecision") == "amend":
        basket = mock.amend_basket(basket, v.get("unavailableItems") or [], v.get("substitutes") or [],
                                   v.get("acceptedSubstitutes") or [])
        result.update({"basket": basket, "amendDecision": None, "acceptedSubstitutes": [], "substitutes": []})
    unavailable = mock.check_lines(basket)
    result.update({"allAvailable": not unavailable, "unavailableItems": unavailable})
    info(job, f"{len(basket)} lines, {len(unavailable)} unavailable")
    return result


@router.task(task_type=g5("reserve-stock"))
async def reserve_stock(job: Job) -> dict:
    if mock.stock_service_down():
        service_failure(job, "STOCK_SERVICE_UNAVAILABLE", "stock service")
    taken = mock.taken_lines(job.variables.get("basket") or [])
    if taken:
        # error variables stay on the catch event (no output mapping), so find-substitutes reads them from here
        _stock_taken[job.process_instance_key] = taken
        info(job, f"{len(taken)} lines taken by another customer, BPMN error INSUFFICIENT_STOCK")
        raise BusinessError("INSUFFICIENT_STOCK")
    expires = mock.now() + mock.timedelta(minutes=mock.HOLD_MINUTES)
    reminder = expires - mock.timedelta(minutes=mock.REMINDER_MINUTES_BEFORE)
    reservation_id = mock.new_id("RES")
    info(job, f"{reservation_id} held until {mock.iso(expires)}")
    return {"reservationId": reservation_id, "reservationExpiresAt": mock.iso(expires),
            "reservationReminderAt": mock.iso(reminder)}


@router.task(task_type=g5("find-substitutes"))
async def find_substitutes(job: Job) -> dict:
    unavailable = _stock_taken.pop(job.process_instance_key, None) or job.variables.get("unavailableItems") or []
    substitutes = mock.substitutes_for(unavailable)
    info(job, f"{len(unavailable)} unavailable lines, {len(substitutes)} substitutes found")
    return {"unavailableItems": unavailable, "substitutes": substitutes}


@router.task(task_type=g5("identify-producers"))
async def identify_producers(job: Job) -> dict:
    basket = job.variables.get("basket") or []
    producers = OrderedDict()
    for line in basket:
        product = mock.CATALOGUE[line["productId"]]
        producers.setdefault(product["producerId"], {"producerId": product["producerId"],
                                                     "producerName": product["producerName"]})
    info(job, f"{len(producers)} producers: {', '.join(p['producerName'] for p in producers.values())}")
    return {"producers": list(producers.values())}


@router.task(task_type=g5("determine-arrangements"))
async def determine_arrangements(job: Job) -> dict:
    v = job.variables
    earliest = mock.iso(mock.now() + mock.timedelta(hours=mock.ARRANGEMENT_LEAD_HOURS))
    method = "delivery" if v.get("postcode") else "collection"
    arrangements = [{"producerId": p["producerId"], "producerName": p["producerName"], "method": method,
                     "earliestDate": earliest} for p in v.get("producers") or []]
    info(job, f"{method} for {len(arrangements)} producers, earliest {earliest}")
    return {"arrangements": arrangements}


@router.task(task_type=g5("calculate-food-miles"))
async def calculate_food_miles(job: Job) -> dict:
    v = job.variables
    postcode = v.get("postcode")
    if not postcode:
        info(job, "no postcode, food miles left out")
        return {}
    miles = mock.food_miles(postcode, [p["producerId"] for p in v.get("producers") or []])
    info(job, f"{miles} miles from {postcode}")
    return {"foodMiles": miles}


@router.task(task_type=g5("calculate-order-total"))
async def calculate_order_total(job: Job) -> dict:
    lines, total = [], mock.money(0)
    for line in job.variables.get("basket") or []:
        product = mock.CATALOGUE[line["productId"]]
        line_total = mock.money(mock.money(product["unitPrice"]) * line["quantity"])
        if product["surplus"]:
            line_total = mock.money(line_total * (1 - mock.SURPLUS_DISCOUNT))
        total += line_total
        lines.append({"productId": line["productId"], "productName": product["productName"],
                      "producerId": product["producerId"], "producerName": product["producerName"],
                      "quantity": line["quantity"], "lineTotal": float(line_total)})
    info(job, f"{len(lines)} lines, total {total}")
    return {"orderLines": lines, "orderTotal": float(total)}


@router.task(task_type=g5("create-order"))
async def create_order(job: Job) -> dict:
    order_id = mock.new_id("ORD")
    info(job, f"order {order_id} created")
    return {"orderId": order_id}


@router.task(task_type=g5("split-order"))
async def split_order(job: Job) -> dict:
    v = job.variables
    subtotals = OrderedDict()
    for line in v.get("orderLines") or []:
        subtotals[line["producerId"]] = subtotals.get(line["producerId"], mock.money(0)) + mock.money(line["lineTotal"])
    producer_orders = [{"producerOrderId": f"{v['orderId']}-P{n}", "producerId": pid, "subtotal": float(amount)}
                       for n, (pid, amount) in enumerate(subtotals.items(), start=1)]
    info(job, f"{len(producer_orders)} producer orders: "
              + ", ".join(f"{p['producerId']} {p['subtotal']:.2f}" for p in producer_orders))
    return {"producerOrders": producer_orders}


# hand-over from FN1 to FN2 (S2). the end event "Order awaiting payment" of process_order will run this job
# (the fn1 change requested on #186), and the message starts process_payment. only an order that FN1 placed reaches FN2

HANDOVER_MESSAGE = g5("order-awaiting-payment")
HANDOVER_VARIABLES = ("orderId", "customerId", "orderTotal", "producerOrders", "reservationId", "reservationExpiresAt")


@router.task(task_type=g5("start-payment"))
async def start_payment(job: Job) -> dict:
    v = job.variables
    variables = {name: v[name] for name in HANDOVER_VARIABLES if name in v}
    try:
        # orderId is the correlation key: while a payment for the order is active, a second message starts no
        # new instance. the message id also rejects a duplicate within the message time to live (60 s)
        await _client.publish_message(HANDOVER_MESSAGE, correlation_key=v["orderId"], variables=variables,
                                      message_id=f"{HANDOVER_MESSAGE}-{v['orderId']}")
    except MessageAlreadyExistsError:
        info(job, f"{HANDOVER_MESSAGE} for {v['orderId']} already published")
        return {}
    info(job, f"{HANDOVER_MESSAGE} published, process_payment starts for {v['orderId']}")
    return {}


# shared by FN1 and FN2

@router.task(task_type=g5("release-stock"))
async def release_stock(job: Job) -> dict:
    info(job, f"reservation {job.variables.get('reservationId')} released")
    return {}


@router.task(task_type=g5("notify-customer"))
async def notify_customer(job: Job) -> dict:
    v = job.variables
    if job.element_id == "Task_SendReminder":
        text = f"reminder: items reserved until {v.get('reservationExpiresAt')}"
    elif job.element_id == "Task_TellCustomerUnavailable":
        text = "checkout is not available now, please try again later"
    else:
        text = f"order {v.get('orderId')} cancelled, reason {v.get('paymentStatus')}"
    info(job, f"to customer {v.get('customerId')}: {text}")
    return {}


# FN2 Process payment

async def _answer_later(order_id: str, result: str, reference: str) -> None:
    await asyncio.sleep(mock.PAYMENT_ANSWER_DELAY_SECONDS)
    if result == "confirmed":
        name, variables = "payment-confirmed", {"paymentReference": reference}
    else:
        name, variables = "payment-declined", {"declineReason": "card_declined"}
    await _client.publish_message(name, correlation_key=order_id, variables=variables,
                                  time_to_live_in_milliseconds=120000, message_id=f"{name}-{reference}")
    log.info("%-15s %s | %-26s %s", "payment service", order_id, "message", f"{name} published ({reference})")


@router.task(task_type=g5("submit-payment"))
async def submit_payment(job: Job) -> dict:
    v = job.variables
    if mock.payment_service_down():
        service_failure(job, "PAYMENT_SERVICE_UNAVAILABLE", "payment service")
    order_id, method = v["orderId"], v.get("paymentMethod")
    result = mock.payment_result(method)
    if result == "unavailable":
        # the request does not reach the service, so no attempt is recorded and nothing is refunded
        service_failure(job, "PAYMENT_SERVICE_UNAVAILABLE", "payment service")
    reference = mock.new_id("pi_mock")
    payment_attempts.append({"orderId": order_id, "paymentMethod": method, "amount": v.get("orderTotal"),
                             "reference": reference, "result": result})
    if result == "no_answer":
        # the service accepts the request and sends no message, so the 5-minute timer fires
        info(job, f"{v.get('orderTotal')} GBP with {method}, accepted, no answer will come")
        return {"lastPaymentAttempt": reference}
    # the sandbox answers later, like a webhook
    task = asyncio.create_task(_answer_later(order_id, result, reference))
    _background.add(task)
    task.add_done_callback(_background.discard)
    info(job, f"{v.get('orderTotal')} GBP with {method}, answer in {mock.PAYMENT_ANSWER_DELAY_SECONDS:g}s: {result}")
    return {"lastPaymentAttempt": reference}


@router.task(task_type=g5("refund-payment"))
async def refund_payment(job: Job) -> dict:
    reference = job.variables.get("paymentReference")
    status = "REFUNDED" if reference else "NOTHING_TO_REFUND"
    info(job, f"compensation: {status} {reference or ''}")
    return {"refundStatus": status}


@router.task(task_type=g5("confirm-order"))
async def confirm_order(job: Job) -> dict:
    info(job, f"order {job.variables.get('orderId')} confirmed, confirmation sent to the customer")
    return {"orderStatus": "CONFIRMED"}


@router.task(task_type=g5("update-stock"))
async def update_stock(job: Job) -> dict:
    if mock.stock_update_fails():
        service_failure(job, "STOCK_UPDATE_FAILED", "stock update")
    info(job, f"reservation {job.variables.get('reservationId')} turned into a sale")
    return {}


@router.task(task_type=g5("record-stock-discrepancy"))
async def record_stock_discrepancy(job: Job) -> dict:
    info(job, f"stock discrepancy recorded for order {job.variables.get('orderId')}")
    return {}


@router.task(task_type=g5("notify-producer"))
async def notify_producer(job: Job) -> dict:
    producer_order = job.variables.get("producerOrder") or {}
    if mock.notification_fails_for(producer_order.get("producerId")):
        service_failure(job, "NOTIFICATION_FAILED", "notification service")
    info(job, f"producer {producer_order.get('producerId')} notified of {producer_order.get('producerOrderId')}")
    return {}


@router.task(task_type=g5("record-failed-notification"))
async def record_failed_notification(job: Job) -> dict:
    producer_order = job.variables.get("producerOrder") or {}
    info(job, f"failed notification recorded for {producer_order.get('producerOrderId')}")
    return {}


@router.task(task_type=g5("record-payment"))
async def record_payment(job: Job) -> dict:
    v = job.variables
    split = v.get("paymentSplit") or {}
    info(job, f"payment {v.get('paymentReference')} recorded, commission {split.get('commission')}")
    return {"settlementRecordId": mock.new_id("SET")}


@router.task(task_type=g5("cancel-order"))
async def cancel_order(job: Job) -> dict:
    info(job, f"order {job.variables.get('orderId')} cancelled, reason {job.variables.get('paymentStatus')}")
    return {"orderStatus": "CANCELLED"}


# P07 Settle producer payments. the model has no error events: a failure fails the job, Zeebe retries it,
# and after the last retry Operate shows an incident (settle-producer-payments.md, section 8)

PAYOUT_RESULT_MESSAGE = "payout-result"
BANK_DETAILS_MESSAGE = "bank-details-received"


def settlement_failure(job: Job, service: str) -> None:
    """Fail the job on every try. Unlike service_failure, never a BPMN error."""
    left = job.retries - 1
    info(job, f"{service} unavailable, " + (f"{left} retries left" if left > 0 else "no retries left, incident"))
    raise RuntimeError(f"mock {service} unavailable")


def _later(coroutine) -> None:
    task = asyncio.create_task(coroutine)
    _background.add(task)
    task.add_done_callback(_background.discard)


async def _publish_later(sender: str, name: str, correlation_key: str, variables: dict, message_id: str) -> None:
    await asyncio.sleep(mock.PAYMENT_ANSWER_DELAY_SECONDS)
    try:
        # the message id rejects a second copy of the same answer while the first is buffered
        await _client.publish_message(name, correlation_key=correlation_key, variables=variables,
                                      time_to_live_in_milliseconds=mock.SETTLEMENT_MESSAGE_TTL_MS,
                                      message_id=message_id)
    except MessageAlreadyExistsError:
        log.info("%-15s %s | %-26s %s", sender, correlation_key, "message", f"{name} already published")
        return
    except Exception as error:
        # nobody awaits this task, so log the error here instead of losing it
        log.error("%-15s %s | %-26s %s", sender, correlation_key, "message", f"{name} not published: {error!r}")
        return
    log.info("%-15s %s | %-26s %s", sender, correlation_key, "message", f"{name} published")


@router.task(task_type=g5("collect-settlement-data"))
async def collect_settlement_data(job: Job) -> dict:
    run = mock.collect_settlement(job.process_instance_key)
    settlements = [{"producerId": s["producerId"], "producerName": s["producerName"],
                    "grossAmount": float(s["grossAmount"]), "commission": float(s["commission"]),
                    "refunds": float(s["refunds"]), "carriedIn": float(s["carriedIn"]),
                    "netAmount": float(s["netAmount"]), "bankDetailsOnFile": bool(s["bankDetailsOnFile"])}
                   for s in run["producerSettlements"]]
    info(job, f"{run['settlementRunId']} {run['periodStart']} to {run['periodEnd']}: {len(settlements)} producers, "
              f"total {run['runTotal']}")
    return {"settlementRunId": run["settlementRunId"], "periodStart": run["periodStart"],
            "periodEnd": run["periodEnd"], "runTotal": float(run["runTotal"]), "producerSettlements": settlements}


@router.task(task_type=g5("release-settlement-balances"))
async def release_settlement_balances(job: Job) -> dict:
    v = job.variables
    released = mock.release_settlement(v["settlementRunId"], v.get("approvalNote"))
    info(job, f"{v['settlementRunId']} stopped, {released} items released: {v.get('approvalNote')}")
    return {}


# the handlers below run inside the sub-process "Settle each producer". its input mappings declare
# payoutAction, payoutAttempt, payoutRequestId, payoutStatus, payoutReference, failureReason, retryDecision and
# reviewNote as local variables. a completed job's variable goes up to the nearest scope that has the name,
# else to the process instance, where the parallel instances would overwrite each other. so these handlers
# return only names from that list
SUBPROCESS_VARIABLES = ("payoutAction", "payoutAttempt", "payoutRequestId", "payoutStatus", "payoutReference",
                        "failureReason", "retryDecision", "reviewNote")


@router.task(task_type=g5("request-bank-details"))
async def request_bank_details(job: Job) -> dict:
    v = job.variables
    producer_id = v["settlement"]["producerId"]
    reference = mock.request_bank_details(v["settlementRunId"], producer_id)
    if mock.bank_details_reply():
        # the reply carries only the reference, so no bank account number is a process variable (NFR01)
        _later(_publish_later("producer", BANK_DETAILS_MESSAGE, reference, {},
                              message_id=f"{BANK_DETAILS_MESSAGE}-{reference}"))
        info(job, f"bank details requested from {producer_id}, reference {reference}, "
                  f"reply in {mock.PAYMENT_ANSWER_DELAY_SECONDS:g}s")
    else:
        info(job, f"bank details requested from {producer_id}, reference {reference}, no reply will come")
    return {}


@router.task(task_type=g5("save-bank-details"))
async def save_bank_details(job: Job) -> dict:
    v = job.variables
    producer_id = v["settlement"]["producerId"]
    details = mock.save_bank_details(v["settlementRunId"], producer_id)
    info(job, f"bank details of {producer_id} on file ({details})")
    return {}


@router.task(task_type=g5("send-payout"))
async def send_payout(job: Job) -> dict:
    v = job.variables
    if mock.payout_service_down():
        settlement_failure(job, "payout service")
    settlement, attempt = v["settlement"], int(v.get("payoutAttempt") or 1)
    payout, new = mock.send_payout(v["settlementRunId"], settlement["producerId"], attempt, settlement["netAmount"])
    request_id = payout["payoutRequestId"]
    if payout["answers"] and not payout["scheduled"]:
        # the service answers later, like a webhook. a job retry with the same key schedules nothing new
        payout["scheduled"] = True
        _later(_publish_later("payout service", PAYOUT_RESULT_MESSAGE, request_id, mock.payout_message(payout),
                              message_id=f"{PAYOUT_RESULT_MESSAGE}-{request_id}"))
    info(job, f"{float(mock.money(settlement['netAmount'])):.2f} GBP to {settlement['producerId']}, attempt {attempt}, "
              f"{request_id} {'sent' if new else 'already sent'}: {payout['result']}")
    return {"payoutRequestId": request_id}


@router.task(task_type=g5("check-payout-status"))
async def check_payout_status(job: Job) -> dict:
    request_id = job.variables.get("payoutRequestId")
    status = mock.check_payout(request_id)
    info(job, f"{request_id}: {status['payoutStatus']} {status['payoutReference'] or status['failureReason'] or ''}")
    return status


@router.task(task_type=g5("record-payout-attempt"))
async def record_payout_attempt(job: Job) -> dict:
    v = job.variables
    attempt = {"settlementRunId": v["settlementRunId"], "producerId": v["settlement"]["producerId"],
               "payoutAttempt": v.get("payoutAttempt"), "payoutRequestId": v.get("payoutRequestId"),
               "payoutStatus": v.get("payoutStatus"), "payoutReference": v.get("payoutReference"),
               "failureReason": v.get("failureReason")}
    mock.record_payout_attempt(attempt)
    info(job, f"attempt {attempt['payoutAttempt']} of {attempt['producerId']} recorded: {attempt['payoutStatus']}")
    return {}


# after the sub-process

@router.task(task_type=g5("record-settlement-run"))
async def record_settlement_run(job: Job) -> dict:
    v = job.variables
    results = v.get("settlementResults") or []
    mock.record_settlement_run(v["settlementRunId"], results)
    outcomes = OrderedDict((outcome, 0) for outcome in ("PAID", "CARRIED", "HELD"))
    for result in results:
        outcomes[result.get("outcome")] = outcomes.get(result.get("outcome"), 0) + 1
    info(job, f"{v['settlementRunId']} recorded: " + ", ".join(f"{n} {o}" for o, n in outcomes.items()))
    return {}


@router.task(task_type=g5("send-settlement-statement"))
async def send_settlement_statement(job: Job) -> dict:
    v = job.variables
    result = v["result"]
    statement = mock.send_statement(v["settlementRunId"], result)
    info(job, f"statement to {result['producerId']}: {statement['outcome']} {statement['netAmount']} "
              f"{statement['payoutReference'] or ''}")
    return {}
