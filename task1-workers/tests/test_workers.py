"""Unit tests of the job workers. No cluster is necessary.

    cd task1-workers
    python -m pytest
"""

import asyncio
import importlib
import logging
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from pyzeebe.errors import BusinessError

import handlers
import mock_services as mock

MODELS = Path(__file__).resolve().parents[2] / "task1-bpmn" / "operational"
HANDLERS = {task.type: task.original_function for task in handlers.router.tasks}
BASKET = [{"productId": "P-101", "quantity": 2}, {"productId": "P-102", "quantity": 1},
          {"productId": "P-201", "quantity": 1}]


def job(job_type: str, variables: dict, retries: int = 3, key: int = 1):
    return SimpleNamespace(type=job_type, variables=variables, element_id="", bpmn_process_id="test",
                           process_instance_key=key, retries=retries)


def run(job_type: str, variables: dict, **kwargs) -> dict:
    result = asyncio.run(HANDLERS[job_type](job(job_type, variables, **kwargs)))
    variables.update(result)
    return result


@pytest.mark.parametrize("model", ["process-order.bpmn", "process-payment.bpmn", "settle-producer-payments.bpmn"])
def test_each_job_type_of_the_diagram_has_a_handler(model):
    types = set(re.findall(r'zeebe:taskDefinition type="([^"]+)"', (MODELS / model).read_text(encoding="utf-8")))
    assert types and types <= set(HANDLERS)


@pytest.mark.parametrize("process, model_file", [("order", "process-order.bpmn"), ("payment", "process-payment.bpmn"),
                                                 ("settlement", "settle-producer-payments.bpmn")])
def test_each_worker_serves_exactly_the_prefixed_job_types_of_its_diagram(process, model_file):
    # the module cluster is shared, so a worker must not take the plain job types of other groups
    import worker
    served = {task.type for task in worker.tasks_for(process)}
    model = (MODELS / model_file).read_text(encoding="utf-8")
    assert served == set(re.findall(r'zeebe:taskDefinition type="([^"]+)"', model))
    assert all(job_type.startswith(handlers.PREFIX) for job_type in served)


def test_order_split_adds_up_to_the_order_total():
    v = {"basket": [dict(line) for line in BASKET]}
    for job_type in ("check-stock", "calculate-order-total", "create-order", "split-order"):
        run(handlers.g5(job_type), v)
    assert v["allAvailable"] is True
    subtotals = sum(Decimal(str(p["subtotal"])) for p in v["producerOrders"])
    assert subtotals == mock.money(v["orderTotal"])
    assert {p["producerId"] for p in v["producerOrders"]} == {"PR-01", "PR-02"}


def test_surplus_discount_on_the_sourdough():
    v = {"basket": [{"productId": "P-201", "quantity": 1}]}
    run(handlers.g5("calculate-order-total"), v)
    assert v["orderTotal"] == 4.05  # 4.50 less the 10% surplus discount (R15)


def test_earliest_date_is_at_least_48_hours_after_the_order():
    v = {"producers": [{"producerId": "PR-01", "producerName": "Valley Farm"}], "postcode": "BS16 1QY"}
    run(handlers.g5("determine-arrangements"), v)
    earliest = datetime.strptime(v["arrangements"][0]["earliestDate"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    assert earliest >= datetime.now(timezone.utc) + timedelta(hours=48) - timedelta(minutes=1)
    assert v["arrangements"][0]["method"] == "delivery"


@pytest.mark.parametrize("total, subtotals, amounts, commission", [
    ("48.60", ["30.00", "18.60"], ["28.50", "17.67"], "2.43"),            # run P1 on the cluster
    ("25.44", ["12.35", "8.10", "4.99"], ["11.73", "7.70", "4.74"], "1.27"),  # run P8 on the cluster
])
def test_commission_rule_of_the_script_task(total, subtotals, amounts, commission):
    # the FEEL of "Calculate producer amounts and commission":
    # amount = round half up(subtotal * 0.95, 2), commission = orderTotal - sum(amounts)
    got = [Decimal(s) * Decimal("0.95") for s in subtotals]
    got = [a.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) for a in got]
    assert got == [Decimal(a) for a in amounts]
    assert Decimal(total) - sum(got) == Decimal(commission)
    assert sum(got) + Decimal(commission) == Decimal(total)


async def _submit(method: str, retries: int = 3) -> list:
    published = []

    class FakeClient:
        async def publish_message(self, name, correlation_key, variables=None, **kwargs):
            published.append((name, correlation_key, variables or {}))

    handlers.set_client(FakeClient())
    await HANDLERS[handlers.g5("submit-payment")](job(handlers.g5("submit-payment"), {"orderId": "ORD-T", "paymentMethod": method,
                                                            "orderTotal": 48.60}, retries=retries))
    await asyncio.sleep(0.05)
    return published


def test_handover_message_starts_fn2_with_the_order_variables():
    published = []

    class FakeClient:
        async def publish_message(self, name, correlation_key, variables=None, **kwargs):
            published.append((name, correlation_key, variables or {}, kwargs.get("message_id")))

    handlers.set_client(FakeClient())
    v = {"orderId": "ORD-H", "customerId": "demo", "orderTotal": 12.05, "producerOrders": [], "reservationId": "RES-1",
         "reservationExpiresAt": "2026-12-01T12:00:00Z", "basket": [], "orderLines": []}
    asyncio.run(HANDLERS[handlers.g5("start-payment")](job(handlers.g5("start-payment"), v)))
    name, key, variables, message_id = published[0]
    model = (MODELS / "process-payment.bpmn").read_text(encoding="utf-8")
    assert f'name="{name}"' in model and key == "ORD-H" and message_id.endswith("ORD-H")
    assert set(variables) == set(handlers.HANDOVER_VARIABLES)


@pytest.mark.parametrize("method, message", [
    ("pm_card_visa", "payment-confirmed"),
    ("pm_card_chargeDeclined", "payment-declined"),
    ("pm_simulate_no_answer", None),
])
def test_mock_payment_result_for_each_sandbox_method(monkeypatch, method, message):
    monkeypatch.setattr(mock, "PAYMENT_ANSWER_DELAY_SECONDS", 0)
    published = asyncio.run(_submit(method))
    if message is None:
        assert published == []
    else:
        assert [(name, key) for name, key, _ in published] == [(message, "ORD-T")]
    if message == "payment-confirmed":
        assert "paymentReference" in published[0][2]


def test_payment_service_unavailable_fails_then_throws_the_bpmn_error():
    with pytest.raises(RuntimeError):
        asyncio.run(_submit("pm_simulate_unavailable", retries=3))
    with pytest.raises(BusinessError) as error:
        asyncio.run(_submit("pm_simulate_unavailable", retries=1))
    assert error.value.error_code == "PAYMENT_SERVICE_UNAVAILABLE"


def test_stock_taken_after_the_check_throws_insufficient_stock(monkeypatch):
    monkeypatch.setenv("MOCK_STOCK_TAKEN", "P-201")
    v = {"basket": [dict(line) for line in BASKET]}
    run(handlers.g5("check-stock"), v)
    assert v["allAvailable"] is True  # the check runs before the other customer takes the stock
    with pytest.raises(BusinessError) as error:
        run(handlers.g5("reserve-stock"), v, key=7)
    assert error.value.error_code == "INSUFFICIENT_STOCK"
    run(handlers.g5("find-substitutes"), v, key=7)
    assert [item["productId"] for item in v["unavailableItems"]] == ["P-201"]


def test_each_substitute_states_its_allergens():
    # a substitute comes from another producer, so its allergens can differ (LP10)
    unavailable = [{"productId": "P-202", "requestedQuantity": 1}]
    substitutes = mock.substitutes_for(unavailable)
    assert substitutes and all(s["allergenInfo"].startswith("Allergens: ") for s in substitutes)
    assert substitutes[0]["allergenInfo"] == "Allergens: gluten (rye), sesame"
    assert mock.allergen_info(mock.CATALOGUE["P-101"]) == "Allergens: none"


def test_amendment_replaces_the_unavailable_line_with_the_accepted_substitute():
    basket = [{"productId": "P-101", "quantity": 1}, {"productId": "P-202", "quantity": 1}]
    unavailable = mock.check_lines(basket)
    substitutes = mock.substitutes_for(unavailable)
    assert [s["productId"] for s in substitutes] == ["P-301"]
    amended = mock.amend_basket(basket, unavailable, substitutes, ["P-301"])
    assert [line["productId"] for line in amended] == ["P-101", "P-301"]
    assert mock.check_lines(amended) == []


# P07 Settle producer payments

SETTLEMENT_MODEL = MODELS / "settle-producer-payments.bpmn"
SETTLEMENT_FIELDS = {"producerId": str, "producerName": str, "grossAmount": float, "commission": float,
                     "refunds": float, "carriedIn": float, "netAmount": float, "bankDetailsOnFile": bool}
PAYOUT_FIELDS = {"payoutStatus", "payoutReference", "failureReason"}
DMN = "{https://www.omg.org/spec/DMN/20191111/MODEL/}"
BPMN = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"
ZEEBE = "{http://camunda.org/schema/zeebe/1.0}"
DESIGN = MODELS / "settle-producer-payments.md"
# the output element of "Settle each producer", as outcome() below and check.py rebuild it
OUTPUT_ELEMENT = ('={producerId: settlement.producerId, producerName: settlement.producerName, '
                  'netAmount: settlement.netAmount, payoutAction: payoutAction, payoutAttempt: payoutAttempt, '
                  'payoutStatus: payoutStatus, payoutReference: payoutReference, failureReason: failureReason, '
                  'retryDecision: retryDecision, reviewNote: reviewNote, outcome: if payoutStatus = "CONFIRMED" '
                  'then "PAID" else if payoutAction = "PAY" or payoutAction = "HOLD" then "HELD" else "CARRIED"}')


@pytest.fixture
def fresh_settlement(monkeypatch):
    # each test starts from the seed: three producers, no run open, no payout sent
    for name in ("MOCK_SETTLEMENT_LARGE_RUN", "MOCK_PAYOUT_RESULT", "MOCK_PAYOUT_SERVICE_DOWN", "MOCK_BANK_DETAILS_REPLY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(mock, "PAYMENT_ANSWER_DELAY_SECONDS", 0)
    mock.reset_settlement()
    yield
    mock.reset_settlement()


def by_producer(v: dict) -> dict:
    return {s["producerId"]: s for s in v["producerSettlements"]}


def dmn_rules() -> list:
    table = ET.parse(MODELS / "payout-decision.dmn").getroot().find(f"{DMN}decision/{DMN}decisionTable")
    return [tuple(entry.findtext(f"{DMN}text") for entry in rule.findall(f"{DMN}inputEntry") + rule.findall(f"{DMN}outputEntry"))
            for rule in table.findall(f"{DMN}rule")]


def model_element(element_id: str):
    return next(e for e in ET.parse(SETTLEMENT_MODEL).getroot().iter() if e.get("id") == element_id)


def outcome(local: dict) -> str:
    # the "outcome" of OUTPUT_ELEMENT
    if local["payoutStatus"] == "CONFIRMED":
        return "PAID"
    return "HELD" if local["payoutAction"] in ("PAY", "HOLD") else "CARRIED"


def result_of(local: dict) -> dict:
    """One entry of settlementResults, as the output element of "Settle each producer" builds it."""
    s = local["settlement"]
    return {"producerId": s["producerId"], "producerName": s["producerName"], "netAmount": s["netAmount"],
            **{name: local[name] for name in ("payoutAction", "payoutAttempt", "payoutStatus", "payoutReference",
                                              "failureReason", "retryDecision", "reviewNote")},
            "outcome": outcome(local)}


def payout_action(settlement: dict) -> str:
    # the rules of payout-decision.dmn, with the minimum that test_dmn_thresholds reads from the file
    minimum = float(dmn_rules()[0][0].removeprefix("< "))
    if settlement["netAmount"] < minimum:
        return "CARRY_OVER"
    return "PAY" if settlement["bankDetailsOnFile"] is True else "HOLD"


async def _settle(job_type: str, variables: dict, **kwargs) -> tuple:
    """Run one handler with a fake client, and return its result and the messages that it published."""
    published = []

    class FakeClient:
        async def publish_message(self, name, correlation_key, variables=None, **options):
            published.append((name, correlation_key, variables, options))

    handlers.set_client(FakeClient())
    result = await HANDLERS[job_type](job(job_type, variables, **kwargs))
    await asyncio.sleep(0.05)
    variables.update(result)
    return result, published


def settle(job_type: str, variables: dict, **kwargs) -> tuple:
    return asyncio.run(_settle(handlers.g5(job_type), variables, **kwargs))


def instance(v: dict, producer_id: str, attempt: int = 1) -> dict:
    """The variables that a job inside "Settle each producer" sees for one producer."""
    return {"settlementRunId": v["settlementRunId"], "settlement": by_producer(v)[producer_id],
            "payoutAttempt": attempt, "payoutRequestId": None, "payoutStatus": None, "payoutReference": None,
            "failureReason": None, "retryDecision": None, "reviewNote": None,
            "payoutAction": payout_action(by_producer(v)[producer_id])}


@pytest.mark.usefixtures("fresh_settlement")
def test_collect_returns_the_variables_of_section_6():
    v = {}
    settle("collect-settlement-data", v)
    assert re.fullmatch(r"SR-\d{4}-W\d{2}-1", v["settlementRunId"])  # the instance key of job() is 1
    start, end = date.fromisoformat(v["periodStart"]), date.fromisoformat(v["periodEnd"])
    assert start.weekday() == 0 and end.weekday() == 6 and (end - start).days == 6 and end < date.today()
    assert v["settlementRunId"].startswith(f"SR-{start.isocalendar()[0]}-W{start.isocalendar()[1]:02d}")
    assert isinstance(v["runTotal"], float)
    assert [s["producerId"] for s in v["producerSettlements"]] == ["PR-01", "PR-02", "PR-03"]
    for s in v["producerSettlements"]:
        assert set(s) == set(SETTLEMENT_FIELDS)
        assert all(type(s[name]) is kind for name, kind in SETTLEMENT_FIELDS.items())
        net = mock.money(s["grossAmount"]) - mock.money(s["commission"]) - mock.money(s["refunds"]) + mock.money(s["carriedIn"])
        assert mock.money(s["netAmount"]) == net
    assert mock.money(v["runTotal"]) == sum(mock.money(s["netAmount"]) for s in v["producerSettlements"])


@pytest.mark.usefixtures("fresh_settlement")
def test_collect_commission_follows_the_fn2_rule():
    v = {}
    settle("collect-settlement-data", v)
    # amount = round half up(subtotal * 0.95, 2), so the commission of a producer order is the rest of its subtotal
    for producer_id, s in by_producer(v).items():
        subtotals = [p["subtotal"] for r in mock.payment_records for p in r["producerOrders"] if p["producerId"] == producer_id]
        assert mock.money(s["grossAmount"]) == sum(subtotals)
        assert mock.money(s["commission"]) == sum(t - mock.money(t * Decimal("0.95")) for t in subtotals)
    assert sum(mock.money(s["commission"]) for s in v["producerSettlements"]) == sum(
        r["paymentSplit"]["commission"] for r in mock.payment_records)
    w1 = mock.payment_records[0]["paymentSplit"]  # the order of start.py and run P1
    assert [a["amount"] for a in w1["producerAmounts"]] == [Decimal("28.50"), Decimal("17.67")]
    assert w1["commission"] == Decimal("2.43")
    assert by_producer(v)["PR-01"]["refunds"] == 2.00  # R19


@pytest.mark.usefixtures("fresh_settlement")
def test_dmn_thresholds():
    assert dmn_rules() == [("< 5", "-", '"CARRY_OVER"'), (">= 5", "not(true)", '"HOLD"'), (">= 5", "true", '"PAY"')]
    model = SETTLEMENT_MODEL.read_text(encoding="utf-8")
    assert "=runTotal &gt; 10000" in model


@pytest.mark.usefixtures("fresh_settlement")
def test_the_three_producers_take_pay_hold_and_carry_over():
    v = {}
    settle("collect-settlement-data", v)
    assert {pid: payout_action(s) for pid, s in by_producer(v).items()} == {
        "PR-01": "PAY", "PR-02": "HOLD", "PR-03": "CARRY_OVER"}
    assert v["runTotal"] <= 10000  # no approval for the normal week


@pytest.mark.usefixtures("fresh_settlement")
def test_large_run_flag_takes_the_run_over_the_approval_limit(monkeypatch):
    monkeypatch.setenv("MOCK_SETTLEMENT_LARGE_RUN", "1")
    mock.reset_settlement()
    v = {}
    settle("collect-settlement-data", v)
    assert v["runTotal"] > 10000


@pytest.mark.usefixtures("fresh_settlement")
def test_second_collect_takes_nothing_while_the_run_is_open_and_all_after_release():
    first, second, third = {}, {}, {}
    settle("collect-settlement-data", first, key=1)
    settle("collect-settlement-data", second, key=2)
    assert second["producerSettlements"] == [] and second["runTotal"] == 0
    assert second["settlementRunId"] != first["settlementRunId"]
    again = {}
    settle("collect-settlement-data", again, key=1)  # a job retry of the first instance gets the same run
    assert again["settlementRunId"] == first["settlementRunId"]
    settle("release-settlement-balances", dict(first, runDecision="STOP", approvalNote="totals do not match"))
    settle("collect-settlement-data", third, key=3)
    assert third["producerSettlements"] == first["producerSettlements"] and third["runTotal"] == first["runTotal"]


@pytest.mark.usefixtures("fresh_settlement")
def test_send_payout_is_idempotent_for_the_same_key():
    v = {}
    settle("collect-settlement-data", v)
    first, published = settle("send-payout", instance(v, "PR-01"))
    retry, published_again = settle("send-payout", instance(v, "PR-01"))  # a job retry: same key
    assert first == retry and len(published) == 1 and published_again == []
    assert len(mock.payouts) == 1
    new_attempt, _ = settle("send-payout", instance(v, "PR-01", attempt=2))
    assert new_attempt["payoutRequestId"] != first["payoutRequestId"] and len(mock.payouts) == 2


@pytest.mark.usefixtures("fresh_settlement")
def test_payout_result_message_carries_the_three_variables():
    v = {}
    settle("collect-settlement-data", v)
    result, published = settle("send-payout", instance(v, "PR-01"))
    assert set(result) == {"payoutRequestId"}
    name, key, variables, options = published[0]
    model = SETTLEMENT_MODEL.read_text(encoding="utf-8")
    assert f'name="{name}"' in model and 'correlationKey="=payoutRequestId"' in model
    assert options["time_to_live_in_milliseconds"] > 0  # buffered, so it can come before the receive task opens
    assert key == result["payoutRequestId"] and options["message_id"].endswith(key)
    assert set(variables) == PAYOUT_FIELDS
    assert variables["payoutStatus"] == "CONFIRMED" and variables["payoutReference"] and variables["failureReason"] is None


@pytest.mark.usefixtures("fresh_settlement")
def test_failed_once_fails_attempt_1_and_confirms_attempt_2(monkeypatch):
    monkeypatch.setenv("MOCK_PAYOUT_RESULT", "failed_once")
    v = {}
    settle("collect-settlement-data", v)
    _, first = settle("send-payout", instance(v, "PR-01", attempt=1))
    _, second = settle("send-payout", instance(v, "PR-01", attempt=2))
    assert first[0][2]["payoutStatus"] == "FAILED" and first[0][2]["failureReason"]
    assert second[0][2]["payoutStatus"] == "CONFIRMED" and second[0][2]["failureReason"] is None


@pytest.mark.usefixtures("fresh_settlement")
def test_check_payout_status_unknown_request_and_pending(monkeypatch):
    unknown, _ = settle("check-payout-status", {"payoutRequestId": "PO-UNKNOWN"})
    assert unknown["payoutStatus"] == "FAILED" and unknown["failureReason"]
    monkeypatch.setenv("MOCK_PAYOUT_RESULT", "pending")
    v = {}
    settle("collect-settlement-data", v)
    sent, published = settle("send-payout", instance(v, "PR-01"))
    assert published == []  # accepted, no message: the 1-hour timer fires
    pending, _ = settle("check-payout-status", dict(sent))
    confirmed, _ = settle("check-payout-status", dict(sent))
    assert pending == {"payoutStatus": "PENDING", "payoutReference": None, "failureReason": None}
    assert confirmed["payoutStatus"] == "CONFIRMED" and confirmed["payoutReference"] and confirmed["failureReason"] is None


@pytest.mark.usefixtures("fresh_settlement")
def test_bank_details_reply_has_the_run_and_producer_key_and_no_variables():
    v = {}
    settle("collect-settlement-data", v)
    assert by_producer(v)["PR-02"]["bankDetailsOnFile"] is False
    _, published = settle("request-bank-details", instance(v, "PR-02"))
    name, key, variables, options = published[0]
    model = SETTLEMENT_MODEL.read_text(encoding="utf-8")
    assert f'name="{name}"' in model and options["time_to_live_in_milliseconds"] > 0
    assert 'correlationKey="=settlementRunId + &#34;:&#34; + settlement.producerId"' in model
    assert key == f"{v['settlementRunId']}:PR-02" and not variables  # no bank account number in the process (NFR01)
    settle("save-bank-details", instance(v, "PR-02"))
    assert "PR-02" in mock.bank_details


@pytest.mark.usefixtures("fresh_settlement")
def test_no_bank_details_reply_publishes_nothing(monkeypatch):
    monkeypatch.setenv("MOCK_BANK_DETAILS_REPLY", "none")
    v = {}
    settle("collect-settlement-data", v)
    _, published = settle("request-bank-details", instance(v, "PR-02"))
    assert published == []


@pytest.mark.usefixtures("fresh_settlement")
def test_record_run_settles_the_paid_producer_and_carries_the_others():
    v = {}
    settle("collect-settlement-data", v)
    pr = by_producer(v)
    results = [{"producerId": "PR-01", "producerName": pr["PR-01"]["producerName"], "netAmount": pr["PR-01"]["netAmount"],
                "payoutAction": "PAY", "payoutAttempt": 1, "payoutStatus": "CONFIRMED", "payoutReference": "po_mock-1",
                "failureReason": None, "retryDecision": None, "reviewNote": None, "outcome": "PAID"},
               {"producerId": "PR-02", "producerName": pr["PR-02"]["producerName"], "netAmount": pr["PR-02"]["netAmount"],
                "payoutAction": "HOLD", "payoutAttempt": 1, "payoutStatus": None, "payoutReference": None,
                "failureReason": None, "retryDecision": None, "reviewNote": None, "outcome": "HELD"},
               {"producerId": "PR-03", "producerName": pr["PR-03"]["producerName"], "netAmount": pr["PR-03"]["netAmount"],
                "payoutAction": "CARRY_OVER", "payoutAttempt": 1, "payoutStatus": None, "payoutReference": None,
                "failureReason": None, "retryDecision": None, "reviewNote": None, "outcome": "CARRIED"}]
    v["settlementResults"] = results
    settle("record-settlement-run", v)
    settle("record-settlement-run", v)  # a job retry writes nothing twice
    assert mock.settlement_runs[v["settlementRunId"]]["status"] == "RECORDED"
    following = {}
    settle("collect-settlement-data", following, key=2)
    nxt = by_producer(following)
    assert set(nxt) == {"PR-02", "PR-03"}  # PR-01 was paid, so nothing of it comes again
    for pid in ("PR-02", "PR-03"):
        assert nxt[pid]["carriedIn"] == pr[pid]["netAmount"] and nxt[pid]["netAmount"] == pr[pid]["netAmount"]
        assert nxt[pid]["grossAmount"] == 0 and nxt[pid]["commission"] == 0
    for result in results:
        settle("send-settlement-statement", {"settlementRunId": v["settlementRunId"], "result": result})
        settle("send-settlement-statement", {"settlementRunId": v["settlementRunId"], "result": result})
    assert sorted(pid for _, pid in mock.statements) == ["PR-01", "PR-02", "PR-03"]  # one statement for each result
    assert mock.statements[(v["settlementRunId"], "PR-01")]["payoutReference"] == "po_mock-1"


@pytest.mark.usefixtures("fresh_settlement")
def test_handlers_inside_the_sub_process_return_only_its_local_variables(monkeypatch):
    mapping = model_element("SubProcess_SettleEachProducer").find(f"{BPMN}extensionElements/{ZEEBE}ioMapping")
    declared = {i.get("target") for i in mapping.findall(f"{ZEEBE}input")}
    assert declared == set(handlers.SUBPROCESS_VARIABLES)
    v = {}
    settle("collect-settlement-data", v)
    returned = set()
    for job_type in ("request-bank-details", "save-bank-details"):
        result, _ = settle(job_type, instance(v, "PR-02"))
        returned |= set(result)
    pr01 = instance(v, "PR-01")
    for job_type in ("send-payout", "check-payout-status", "record-payout-attempt"):
        result, _ = settle(job_type, pr01)  # settle() adds the result to pr01, as Zeebe does
        returned |= set(result)
    assert returned == {"payoutRequestId", "payoutStatus", "payoutReference", "failureReason"}
    assert returned <= declared
    statement, _ = settle("send-settlement-statement", {"settlementRunId": v["settlementRunId"],
                                                        "result": {"producerId": "PR-01", "outcome": "PAID"}})
    assert statement == {}  # a statement instance returns nothing to the process


@pytest.mark.usefixtures("fresh_settlement")
def test_no_settlement_handler_throws_a_bpmn_error(monkeypatch):
    # the model has no error events, so a failure must stay a plain job failure, then an incident
    monkeypatch.setenv("MOCK_PAYOUT_SERVICE_DOWN", "1")
    v = {}
    settle("collect-settlement-data", v, retries=1)
    for retries in (3, 2, 1):
        with pytest.raises(RuntimeError) as error:
            settle("send-payout", instance(v, "PR-01"), retries=retries)
        assert not isinstance(error.value, BusinessError)
    assert mock.payouts == {}  # the request never reached the service
    pr02 = instance(v, "PR-02")
    for job_type in ("request-bank-details", "save-bank-details", "check-payout-status", "record-payout-attempt"):
        settle(job_type, pr02, retries=1)  # the last retry completes, with no BPMN error
    v["settlementResults"] = []
    settle("record-settlement-run", v, retries=1)
    settle("release-settlement-balances", v, retries=1)
    source = Path(handlers.__file__).read_text(encoding="utf-8")
    assert "BusinessError" not in source[source.index("# P07 Settle producer payments"):]


@pytest.mark.usefixtures("fresh_settlement")
def test_run_id_is_unique_for_each_instance_also_in_a_new_worker_process():
    first, second, again = {}, {}, {}
    settle("collect-settlement-data", first, key=101)
    importlib.reload(mock)  # a new worker process: all the state of the mock is new
    assert mock.settlement_runs == {} and mock.payouts == {}
    settle("collect-settlement-data", second, key=102)
    assert first["settlementRunId"].endswith("-101") and second["settlementRunId"].endswith("-102")
    assert first["settlementRunId"] != second["settlementRunId"]
    settle("collect-settlement-data", again, key=102)  # a job retry of the same instance
    assert again["settlementRunId"] == second["settlementRunId"]


@pytest.mark.usefixtures("fresh_settlement")
def test_record_and_statement_of_a_run_this_worker_did_not_collect_fail():
    before = [dict(item) for item in mock.settlement_items]
    foreign = {"settlementRunId": "SR-2026-W48-999", "settlementResults": [
        {"producerId": "PR-02", "producerName": "Harbourside Bakery", "netAmount": 17.67, "outcome": "HELD"}]}
    with pytest.raises(RuntimeError) as error:
        settle("record-settlement-run", foreign, retries=1)
    assert not isinstance(error.value, BusinessError)
    with pytest.raises(RuntimeError):
        settle("send-settlement-statement", {"settlementRunId": "SR-2026-W48-999",
                                             "result": foreign["settlementResults"][0]})
    assert mock.settlement_items == before and mock.statements == {}
    v = {}
    settle("collect-settlement-data", v)
    assert by_producer(v)["PR-02"]["netAmount"] == 17.67 and by_producer(v)["PR-02"]["carriedIn"] == 0
    empty = {}
    settle("collect-settlement-data", empty, key=2)  # a run that collected nothing records an empty summary
    settle("record-settlement-run", dict(empty, settlementResults=[]))
    assert mock.settlement_runs[empty["settlementRunId"]]["status"] == "RECORDED"


@pytest.mark.usefixtures("fresh_settlement")
def test_a_publish_error_is_logged(caplog):
    class BrokenClient:
        async def publish_message(self, name, correlation_key, variables=None, **options):
            raise RuntimeError("gateway down")

    handlers.set_client(BrokenClient())
    with caplog.at_level(logging.ERROR, logger="workers"):
        asyncio.run(handlers._publish_later("payout service", "payout-result", "PO-1", {}, "payout-result-PO-1"))
    assert "payout-result not published" in caplog.text and "gateway down" in caplog.text


@pytest.mark.usefixtures("fresh_settlement")
def test_balance_held_after_a_failed_payout_is_collected_by_the_next_run(monkeypatch):
    monkeypatch.setenv("MOCK_PAYOUT_RESULT", "failed")
    v = {}
    settle("collect-settlement-data", v)
    pr01 = instance(v, "PR-01")
    _, published = settle("send-payout", pr01)
    pr01.update(published[0][2])  # the receive task merges the message
    pr01.update(retryDecision="HOLD", reviewNote="account closed, ask the producer")  # "Review the failed payout"
    v["settlementResults"] = [result_of(pr01)]
    assert v["settlementResults"][0]["outcome"] == "HELD"
    settle("record-settlement-run", v)
    following = {}
    settle("collect-settlement-data", following, key=2)
    assert by_producer(following)["PR-01"]["carriedIn"] == by_producer(v)["PR-01"]["netAmount"]


@pytest.mark.usefixtures("fresh_settlement")
def test_carried_balance_is_paid_when_it_passes_the_minimum():
    v = {}
    settle("collect-settlement-data", v)
    v["settlementResults"] = [result_of(instance(v, "PR-03"))]
    assert v["settlementResults"][0]["outcome"] == "CARRIED"
    settle("record-settlement-run", v)
    mock.add_payment_record("ORD-W4", [("PR-03", "3.90")])  # a new week
    following = {}
    settle("collect-settlement-data", following, key=2)
    pr03 = by_producer(following)["PR-03"]
    assert pr03["carriedIn"] == 3.71 and pr03["netAmount"] == 7.42
    assert payout_action(pr03) == "PAY"


@pytest.mark.usefixtures("fresh_settlement")
def test_failed_payout_gives_a_reason_and_no_reference(monkeypatch):
    monkeypatch.setenv("MOCK_PAYOUT_RESULT", "failed")
    v = {}
    settle("collect-settlement-data", v)
    _, published = settle("send-payout", instance(v, "PR-01"))
    assert published[0][2]["payoutStatus"] == "FAILED" and published[0][2]["failureReason"]
    assert published[0][2]["payoutReference"] is None


@pytest.mark.usefixtures("fresh_settlement")
def test_no_answer_publishes_nothing_and_the_status_check_confirms(monkeypatch):
    monkeypatch.setenv("MOCK_PAYOUT_RESULT", "no_answer")
    v = {}
    settle("collect-settlement-data", v)
    sent, published = settle("send-payout", instance(v, "PR-01"))
    assert published == []
    status, _ = settle("check-payout-status", dict(sent))
    assert status["payoutStatus"] == "CONFIRMED" and status["payoutReference"] and status["failureReason"] is None


@pytest.mark.usefixtures("fresh_settlement")
def test_mock_week_matches_the_table_of_the_design_document():
    text = DESIGN.read_text(encoding="utf-8")
    rows = dict((pid, (float(net), path)) for pid, net, path in
                re.findall(r"^\| (PR-0\d) [^|]+\| [^|]+\| ([\d.]+) \| ([A-Z_]+)", text, flags=re.M))
    total = float(re.search(r"The run total is ([\d.]+)", text).group(1))
    v = {}
    settle("collect-settlement-data", v)
    assert {pid: (s["netAmount"], payout_action(s)) for pid, s in by_producer(v).items()} == rows
    assert v["runTotal"] == total == 59.66


def test_helpers_match_the_model():
    # payout_action(), outcome() and check.py assume these parts of the model. a change of the model breaks this test
    decision = model_element("BusinessRuleTask_DecidePayout").find(f"{BPMN}extensionElements/{ZEEBE}calledDecision")
    assert (decision.get("decisionId"), decision.get("resultVariable")) == ("payout-decision", "payoutAction")
    conditions = {flow: model_element(flow).findtext(f"{BPMN}conditionExpression")
                  for flow in ("Flow_Action_Pay", "Flow_Action_Hold")}
    assert conditions == {"Flow_Action_Pay": '=payoutAction = "PAY"', "Flow_Action_Hold": '=payoutAction = "HOLD"'}
    assert model_element("Gateway_PayoutAction").get("default") == "Flow_Action_CarryOver"
    loop = model_element("SubProcess_SettleEachProducer").find(
        f"{BPMN}multiInstanceLoopCharacteristics/{BPMN}extensionElements/{ZEEBE}loopCharacteristics")
    assert loop.get("inputCollection") == "=producerSettlements" and loop.get("inputElement") == "settlement"
    assert loop.get("outputCollection") == "settlementResults" and loop.get("outputElement") == OUTPUT_ELEMENT
    review = model_element("UserTask_ReviewFailedPayout").find(f"{BPMN}extensionElements/{ZEEBE}ioMapping")
    outputs = {o.get("target"): o.get("source") for o in review.findall(f"{ZEEBE}output")}
    assert outputs["payoutAttempt"] == '=if retryDecision = "RETRY" then payoutAttempt + 1 else payoutAttempt'
