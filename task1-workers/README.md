# Task 1 job workers

**Task:** 6.1 Make the FN1 and FN2 diagrams executable in Camunda (parts a, d, e and f)
**Status:** draft. The job workers and the mock services are complete for all paths of FN1 and FN2. The test runs are in [test-runs.md](test-runs.md).

## 1. Purpose

This folder contains the Python job workers of the two executable processes:

- FN1 Process order (`process_order`), [process-order.md](../task1-bpmn/operational/process-order.md)
- FN2 Process payment (`process_payment`), [process-payment.md](../task1-bpmn/operational/process-payment.md)

Each worker completes the jobs of one job type. The job types and the variables come from section 8 of each design document. The workers call mock services. They call no real service and use no card data (NFR03).

The folder is outside `task1-bpmn/`, because Camunda reads each `.json` file in the synced folder.

## 2. Who does each activity

| Actor | Activities | Where to see it |
|---|---|---|
| The customer | The user tasks, with the Camunda Forms | Tasklist |
| The process engine | The gateways, the timers, the message events, the compensation and the FEEL script of FN2 | Operate |
| The job workers (this folder) | The service, send and business rule tasks | The worker console and Operate |
| The mock services | The stock service, the postcode distance service, the payment service and the notification service | The worker console |

## 3. Files

| File | Content |
|---|---|
| `handlers.py` | The handlers of the 21 job types, all with the prefix `g5-`: 12 for FN1 (with the hand-over `g5-start-payment`) and 11 for FN2. Two of them serve both processes |
| `mock_services.py` | The mock catalogue (5 products, 3 producers) and the mock services |
| `worker.py` | Runs the handlers of one process until you press Ctrl+C: `python worker.py order` or `python worker.py payment` |
| `deploy.py` | Deploys both processes and their four forms in one deployment. `python deploy.py order` or `python deploy.py payment` deploys one process and its two forms |
| `start.py` | Starts a test instance of either process. `python start.py handover` starts FN2 through its message start, as the FN1 end event does |
| `check.py` | Offline checks. No cluster is necessary |
| `scenarios.py` | Runs FN1 and FN2 end to end on the cluster, with no clicks in Tasklist (section 7) |
| `tests/test_workers.py` | Unit tests with pytest. No cluster is necessary |
| `requirements-dev.txt` | The packages for the unit tests |
| `connection.py` | The connection to the cluster, with the settings of `.env` |
| `.env.example` | The settings, with no secret values |
| `test-runs.md` | The record of each test run |

## 4. Set up

You need Python 3.12 and access to the Camunda 8 cluster of the module. Steps 2, 4 and 5 need no API client and no `.env`. You need the API client (steps 1 and 3) only to deploy and to run the workers on the cluster.

1. Create an API client for the cluster. In Camunda Console, open **Clusters**, then the module cluster, then **API**. Select **Create new client** and the scope **Zeebe**. Keep the client secret. Console shows it only once.
2. Install the packages:

   ```
   cd task1-workers
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

   If PowerShell blocks `activate`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or use `.venv\Scripts\python.exe` instead of `python`. On macOS or Linux, use `source .venv/bin/activate`.

3. Copy `.env.example` to `.env`. Paste the values of the API client. Set `CUSTOMER_ID` to your Camunda login.
4. Run the offline checks: `python check.py`. The checks use the models of the branch that you have checked out. All checks must pass.
5. Run the unit tests: `pip install -r requirements-dev.txt`, then `python -m pytest`. All tests must pass.

Do not commit `.env`. The file `.gitignore` excludes it.

If you cannot create an API client, ask the tutor for one. Another option is a local Camunda 8 Run installation: set `ZEEBE_LOCAL=1` and `ZEEBE_ADDRESS=localhost:26500`.

## 5. Deploy

Use one of these two methods:

- **Web Modeler.** Sync the Camunda project with GitHub. Open each process and select **Deploy**. Make sure that the four forms are also deployed.
- **Script.** Run `git fetch`, then `python deploy.py`. The script takes the files from `origin/main` and deploys both processes and the four forms together. Until PR #186 is merged, use `python deploy.py --ref origin/6.1`. The job types with the prefix `g5-`, the message start of FN2 and the new options of the payment form are only on that branch. The workers do not take the jobs of the older models on main.

## 6. Run the main path

1. Start the workers in two terminals: `python worker.py order` and `python worker.py payment`. Keep both terminals open.
2. In a third terminal, start FN1: `python start.py order`.
3. In Tasklist, open "Review and confirm order". Check the order lines, the total and the food miles. Select **Confirm**.
4. In Operate, check that the FN1 instance ended at "Order awaiting payment". FN2 starts by itself from the hand-over message. Take a screenshot.
5. In Tasklist, open "Give payment details". It appears a few seconds after the confirmation. Select `pm_card_visa`.
6. After 3 seconds, the mock payment service publishes `payment-confirmed`. In Operate, check that the FN2 instance ended at "Order confirmed". Take a screenshot.
7. Record each run in [test-runs.md](test-runs.md).

FN1 hands over to FN2 with a message (S2). The FN1 end event "Order awaiting payment" is a message end event that runs the job `g5-start-payment`. The order worker then publishes `g5-order-awaiting-payment`, and the message start of FN2 starts the payment with the order variables. To test FN2 alone, use `python start.py payment` or `python start.py handover`.

## 7. Other paths

| Path | How to start it |
|---|---|
| Unavailable item and amendment | `python start.py order --unavailable`. In "Amend order or cancel", accept "Dark rye loaf" and select **Amend** |
| No postcode, so no food miles | `python start.py order --no-postcode` |
| Payment declined | In "Give payment details", select `pm_card_chargeDeclined` |
| Payment service unavailable | In "Give payment details", select `pm_simulate_unavailable`. Another method: set `MOCK_PAYMENT_SERVICE_DOWN=1` in `.env` and start the workers again |
| No answer from the payment service | In "Give payment details", select `pm_simulate_no_answer`. The request completes, no message arrives, and the 5-minute timer fires |
| Stock service unavailable | Set `MOCK_STOCK_SERVICE_DOWN=1` |
| Stock taken by another customer after the check | Set `MOCK_STOCK_TAKEN=P-201` and start the workers again. "Reserve stock" throws `INSUFFICIENT_STOCK`, and the amend path starts |
| Stock update fails after the payment | Set `MOCK_STOCK_UPDATE_FAILS=1` |
| One producer notification fails | Set `MOCK_FAIL_NOTIFY_PRODUCER=PR-02` |

A mock service that is down fails the job until no retries remain. Then the worker throws the BPMN error of the model, for example `PAYMENT_SERVICE_UNAVAILABLE`.

### Automated runs of FN1 and FN2

`python scenarios.py` runs the processes end to end on the cluster, with no clicks in Tasklist. An E scenario starts `process_order`. A W scenario starts `process_payment` through its message start, as the FN1 end event does. The script runs the workers of both processes, completes the user tasks through the Orchestration Cluster REST API, and checks the end event of each instance. When FN1 does not place the order, it also checks that FN2 does not start.

| Scenario | Path | Expected end events |
|---|---|---|
| E1 | FN1 to FN2: confirm, then pay | "Order awaiting payment", then "Order confirmed" |
| E2 | FN1 to FN2: amend with a substitute, confirm, then pay. Also checks that the substitutes carry their allergens | "Order awaiting payment", then "Order confirmed" |
| E3 | FN1: cancel at the review | "Order not placed", and FN2 does not start |
| E4 | FN1: the only item is unavailable, and no substitute is taken | "Order not placed: no items left", and FN2 does not start |
| W1 | The payment succeeds | "Order confirmed" |
| W2 | Decline, retry, then success | "Order confirmed" |
| W3 | Decline, then cancel | "Order cancelled" |
| W4 | The payment service is unavailable (P5) | "Service unavailable", then "Order cancelled" |
| W5 | The payment service does not answer (P6). Takes about 11 minutes, because of the timers | "Service unavailable", then "Order cancelled" |
| W6 | Three declines (P3) | "Decline limit reached", then "Order cancelled" |

Deploy the current models first (`python deploy.py --ref HEAD`). `python scenarios.py` runs all scenarios except W5. `python scenarios.py W5 E2` runs the scenarios that you name. The script uses the API client of `.env`. It finds the REST address from `ZEEBE_ADDRESS`, or from `ZEEBE_REST_ADDRESS` when you set it. It tries a REST call again after a short outage of the gateway (502, 503 or 504). The script exits with code 1 when a scenario fails.

## 8. Limits

- The stock levels of the mock catalogue do not change. A reservation does not reduce the stock.
- The workers do not cover `settle-producer-payments.bpmn` (task 5.5).
- `customerId` must be the login of a Tasklist user, because `process_order` and `process_payment` assign their user tasks to `=customerId`. `start.py` stops if `CUSTOMER_ID` is not set.
- The retry counters `declineCount` and `unavailableCount` and the commission are FEEL in the diagram, not worker code. The unit tests check the commission rule against runs P1 and P8. Runs P2, P3, P5 and P6 check the counters on the cluster.

## 9. Job types

Each job type has one handler in `handlers.py`. `python -m pytest` checks that each job type of both diagrams has a handler.

All groups of the module share one cluster, and other groups use the same plain job type names. Thus each job type has the prefix `g5-` (`PREFIX` in `handlers.py`). `python worker.py order` serves the FN1 job types and the hand-over, and `python worker.py payment` serves the FN2 job types (`FN1_JOB_TYPES` and `FN2_JOB_TYPES` in `handlers.py`).

| Job type | Process | Task | Reads | Sets | BPMN error |
|---|---|---|---|---|---|
| `g5-check-stock` | FN1 | Check stock | `basket`, and after an amendment `amendDecision`, `unavailableItems`, `substitutes`, `acceptedSubstitutes` | `allAvailable`, `unavailableItems`, and after an amendment `basket` | `STOCK_SERVICE_UNAVAILABLE` |
| `g5-reserve-stock` | FN1 | Reserve stock | `basket` | `reservationId`, `reservationExpiresAt`, `reservationReminderAt` | `INSUFFICIENT_STOCK`, `STOCK_SERVICE_UNAVAILABLE` |
| `g5-find-substitutes` | FN1 | Find substitutes from other producers | `unavailableItems` | `unavailableItems`, `substitutes` | None |
| `g5-identify-producers` | FN1 | Identify producers | `basket` | `producers` | None |
| `g5-determine-arrangements` | FN1 | Determine delivery or collection per producer | `producers`, `postcode` | `arrangements` | None |
| `g5-calculate-food-miles` | FN1 | Calculate food miles | `postcode`, `producers` | `foodMiles`, only when there is a postcode | None |
| `g5-calculate-order-total` | FN1 | Calculate order total with surplus discounts | `basket` | `orderLines`, `orderTotal` | None |
| `g5-create-order` | FN1 | Create marketplace order | None | `orderId` | None |
| `g5-split-order` | FN1 | Split into producer order elements | `orderId`, `orderLines` | `producerOrders` | None |
| `g5-release-stock` | FN1, FN2 | Release stock | `reservationId` | None | None |
| `g5-notify-customer` | FN1, FN2 | Send hold reminder, Tell customer that checkout is unavailable, Tell the customer | `customerId`, `reservationExpiresAt`, `orderId`, `paymentStatus` | None | None |
| `g5-submit-payment` | FN2 | Send payment request | `orderId`, `paymentMethod`, `orderTotal` | `lastPaymentAttempt`. The mock then publishes `payment-confirmed` (with `paymentReference`) or `payment-declined`, with `orderId` as the correlation key | `PAYMENT_SERVICE_UNAVAILABLE` |
| `g5-refund-payment` | FN2 | Refund payment (compensation) | `paymentReference` | `refundStatus` | None |
| `g5-confirm-order` | FN2 | Confirm order | `orderId` | `orderStatus` | None |
| `g5-update-stock` | FN2 | Update stock | `reservationId` | None | `STOCK_UPDATE_FAILED` |
| `g5-record-stock-discrepancy` | FN2 | Record stock discrepancy | `orderId` | None | None |
| `g5-notify-producer` | FN2 | Notify producer | `producerOrder` | None | `NOTIFICATION_FAILED` |
| `g5-record-failed-notification` | FN2 | Record failed notification | `producerOrder` | None | None |
| `g5-record-payment` | FN2 | Record payment for settlement | `paymentReference`, `paymentSplit` | `settlementRecordId` | None |
| `g5-cancel-order` | FN2 | Cancel order | `orderId`, `paymentStatus` | `orderStatus` | None |
| `g5-start-payment` | FN1 to FN2 | End event "Order awaiting payment" of FN1 | `orderId`, `customerId`, `orderTotal`, `producerOrders`, `reservationId`, `reservationExpiresAt` | None. Publishes `g5-order-awaiting-payment` with `orderId` as the correlation key, which starts FN2 | None |
