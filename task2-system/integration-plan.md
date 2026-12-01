# Plan to integrate Task 1 into the Task 2 system

**Task:** 11.3 ([#178](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/178)), part of 11 Model consistency and Task 2 readiness ([#184](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/184))
**Author:** Ishaq Modassir Mushtaq
**Status:** draft for review. Each **Proposal** is a design choice of this plan that the group confirms or changes. Section 7 lists the questions for the module team.

## 1. Purpose and scope

The brief says that the models, processes, services and components of Task 1 "must be retained, developed further and integrated into the final product". Task 2 is a web application built with Django, Django REST Framework, Docker and a relational database ([README.md](README.md)). The operational BPMN models of Task 1 become microservices in this system.

This plan answers four points:

1. For each Task 1 process: the Task 2 service, its REST interface, the data that it owns, and the messages that it sends and receives (sections 3 and 4).
2. What moves from Task 1 without change, and what changes (section 5).
3. The repository layout for Task 2 (section 6).
4. The risks and the open questions (section 7).

It covers the three executable processes of Task 1:

| ID | Process | Process ID | Design document |
|---|---|---|---|
| FN1 | Process order (P04) | `process_order` | [process-order.md](../task1-bpmn/operational/process-order.md) |
| FN2 | Process payment (P05) | `process_payment` | [process-payment.md](../task1-bpmn/operational/process-payment.md) |
| P07 | Settle producer payments | `settle_producer_payments` | [settle-producer-payments.md](../task1-bpmn/operational/settle-producer-payments.md) |

P07 is the extra model of task 5.5. It has no job workers yet ([task1-workers/README.md](../task1-workers/README.md) section 8). This plan includes it, because FN2 writes the payment records that P07 reads (R09). If the group drops P07 from Task 2, sections 3.3 and 4 lose their P07 rows and nothing else changes.

## 2. Principles

| No. | Principle | Reason |
|---|---|---|
| I1 | The BPMN models stay the source of the process logic. Task 2 deploys the same `.bpmn`, `.form` and `.dmn` files. It does not rewrite the flow in Python | The brief asks for the Task 1 models to be retained. The Camunda engine keeps running the gateways, timers, messages, compensation and FEEL |
| I2 | The job types, the message names, the error codes and the process variable names do not change | NFR13: a change of the worker's endpoint needs no change to the `.bpmn` file. The forms, the FEEL conditions and the timers read these names |
| I3 | Each service owns its own data. Another service reads that data only through the REST interface, never through the database | This keeps the services separable, as microservices must be |
| I4 | The database is the record of the business data. The process variables hold the IDs and the values that the gateways, timers and forms need | Operate shows every process variable. Fewer personal and financial data in the engine (NFR01, NFR03) |
| I5 | Each external service stays behind an adapter, with the mock as one implementation and the sandbox or real service as another | The mock stays usable for tests and for the demonstration when a sandbox is down (NFR02, NFR04) |

## 3. Services

**Proposal:** four Django services, one for each function of the strategic model that runs a Task 1 process, and one shared notification service. Each service is a Django and Django REST Framework project in its own Docker container, with its own database in one PostgreSQL server.

| Service | Strategic function | Processes | Owns (data set of [interactions.md](../requirements/strategic/interactions.md) section 4.2) | Replaces in Task 1 |
|---|---|---|---|---|
| Catalogue service | F01 Catalogue management | FN1 (stock), FN2 (stock update) | DS1 Product catalogue: products, producers, stock, stock reservations. DS4 surplus discounts and food miles | `CATALOGUE` and the stock functions of `mock_services.py` |
| Order service | F02 Order management | FN1 | DS2 Order records: marketplace orders, producer orders, arrangements | `g5-create-order` and `g5-split-order`, which only make IDs today |
| Payment service | F03 Finance and settlements | FN2, P07 | DS3 Payment and settlement records: payments, attempts, producer amounts, commission, settlement runs, payouts | The payment functions of `mock_services.py` |
| Notification service | E03 (Q3 is open) | FN1, FN2, P07 | The notification log | The `info()` log lines of the notify handlers |

The postcode distance service (E04) stays an adapter of the catalogue service until Q3 is answered.

### 3.1 FN1 Process order

| Item | Plan |
|---|---|
| Owning service | Order service. The catalogue service does the stock work |
| Start | The customer presses Checkout. `POST /api/orders/checkout` with the basket creates the instance of `process_order` with `customerId`, `basket` and `postcode` |
| REST interface (order service) | `POST /api/orders/checkout`. `GET /api/orders/{orderId}`. `GET /api/producer-orders?producerId=` for the producer's incoming orders (P06) |
| REST interface (catalogue service) | `GET /api/products`. `POST /api/stock/check`. `POST /api/reservations`. `DELETE /api/reservations/{reservationId}`. `GET /api/products/{productId}/substitutes`. `GET /api/food-miles?postcode=&producerIds=` |
| Job types | `g5-check-stock`, `g5-reserve-stock`, `g5-find-substitutes`, `g5-release-stock`, `g5-identify-producers`, `g5-determine-arrangements`, `g5-calculate-food-miles`, `g5-calculate-order-total`, `g5-create-order`, `g5-split-order`, `g5-notify-customer`, `g5-start-payment` |
| Errors | `INSUFFICIENT_STOCK` (the reservation finds the stock gone), `STOCK_SERVICE_UNAVAILABLE` (the catalogue service does not answer after the job retries) |
| User tasks | "Amend order or cancel" and "Review and confirm order" (section 5.3) |
| Sends | The message `g5-order-awaiting-payment` (through `g5-start-payment`), with `orderId` as the correlation key. It starts FN2 (S2) |
| Receives | No message. The timers read `reservationExpiresAt` and `reservationReminderAt`, which the catalogue service sets |

### 3.2 FN2 Process payment

| Item | Plan |
|---|---|
| Owning service | Payment service |
| Start | The message `g5-order-awaiting-payment` from FN1. The plain start "Payment started directly" stays for tests |
| REST interface (payment service) | `GET /api/payments?orderId=`. `POST /api/payments/webhook` for the sandbox's answers. `POST /api/payments/{paymentReference}/refund` for the compensation |
| Job types | `g5-submit-payment`, `g5-refund-payment`, `g5-record-payment` (payment service). `g5-confirm-order`, `g5-cancel-order` (order service). `g5-update-stock`, `g5-release-stock`, `g5-record-stock-discrepancy` (catalogue service). `g5-notify-producer`, `g5-record-failed-notification`, `g5-notify-customer` (notification service) |
| Errors | `PAYMENT_SERVICE_UNAVAILABLE`, `STOCK_UPDATE_FAILED`, `NOTIFICATION_FAILED` |
| User tasks | "Give payment details" and "Choose to retry or cancel" (section 5.3) |
| Sends | The payment request to E01 (M05). The order confirmation (M07). The producer notifications (M08, M09) |
| Receives | `payment-confirmed` and `payment-declined`, correlated on `orderId`. Today the mock publishes them. In Task 2 the webhook endpoint publishes them when the sandbox answers |
| Hands on | The payment record, the producer amounts and the commission (`paymentSplit`) for P07 (R09) |

### 3.3 P07 Settle producer payments

| Item | Plan |
|---|---|
| Owning service | Payment service |
| Start | The timer "Every Monday at 06:00" (DR1). A finance manager can also start a run by hand |
| REST interface (payment service) | `GET /api/settlements/{settlementRunId}`. `GET /api/settlements?producerId=` for the producer's statements. `POST /api/payouts/webhook` for the payout answers |
| Job types | `collect-settlement-data`, `release-settlement-balances`, `request-bank-details`, `save-bank-details`, `send-payout`, `check-payout-status`, `record-payout-attempt`, `record-settlement-run`, `send-settlement-statement` |
| Decision | DMN `payout-decision` (DR3), run by the engine |
| User tasks | "Approve the settlement run", "Review the failed payout", "Chase the open payouts". Staff tasks, done in Tasklist (section 5.3) |
| Receives | `payout-result` (correlated on `payoutRequestId`), `bank-details-received` (correlated on `settlementRunId:producerId`) |
| Sends | The payouts to E01 (DR7, Q2). The weekly statements (M10). The request for bank details (O09) |
| To do | Its job types have no `g5-` prefix yet, so another group's worker on the shared cluster could take its jobs. Add the prefix before its workers are written |

## 4. Messages between the services and the engine

| Message | From | To | Correlation key | Process |
|---|---|---|---|---|
| `g5-order-awaiting-payment` | Order worker (`g5-start-payment`) | FN2 message start | `orderId` | FN1 to FN2 |
| `payment-confirmed` | Payment service webhook | FN2 | `orderId` | FN2 |
| `payment-declined` | Payment service webhook | FN2 | `orderId` | FN2 |
| `payout-result` | Payment service webhook | P07 | `payoutRequestId` | P07 |
| `bank-details-received` | The producer pages of the web application, when the producer saves the details | P07 | `settlementRunId:producerId` | P07 |

**Proposal:** each Django service that publishes a message uses one small helper module. That module wraps the publish call of the Orchestration Cluster REST API. `task1-workers/scenarios.py` already uses that API to complete user tasks.

## 5. What is reused and what changes

### 5.1 Reused without change

| Item | Where | How Task 2 uses it |
|---|---|---|
| The three BPMN models | `task1-bpmn/operational/*.bpmn` | Deployed as they are (I1, I2) |
| The DMN table | `payout-decision.dmn` | Deployed as it is |
| The job types, message names, error codes and variable names | Section 8 of each design document, and section 9 of the workers README | The contract between the engine and the services (NFR13) |
| The FEEL logic in the models | The commission split, the retry counters, the 48-hour date | Stays in the models. The unit tests of the workers keep checking the commission rule |
| The handler structure | `task1-workers/handlers.py` | One handler for each job type, which reads variables, calls a service and returns variables or throws the BPMN error. Task 11.5 ([#180](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/180)) structures this code for reuse |
| The retry rule | `service_failure()` in `handlers.py` | Fail the job while retries remain, then throw the BPMN error of the model (NFR04) |
| The scripts and the checks | `deploy.py`, `start.py`, `scenarios.py`, `check.py`, `tests/` | The deployment, the end-to-end runs and the offline checks of Task 2 |
| The Camunda Forms of the staff tasks | The three P07 forms | Staff use them in Tasklist |

### 5.2 Changed

| Item | Task 1 | Task 2 |
|---|---|---|
| The external services | `mock_services.py` simulates the stock, postcode, payment and notification services | Each handler calls a client of the Django service. The mock stays as a second implementation of the same client, chosen by configuration (I5) |
| The stock | The mock stock never changes. A reservation does not reduce it | The catalogue service reserves, releases and sells real stock rows. Two customers cannot reserve the last unit (W3) |
| The payment | The mock answers after `PAYMENT_ANSWER_DELAY_SECONDS` | Stripe test mode, or the mock in Docker. The webhook publishes `payment-confirmed` or `payment-declined`. Never a live system (NFR02) |
| The data | The workers return the data as process variables, for example `orderLines` | The services store the data in PostgreSQL. The workers still return the variables that the forms and gateways read (I4) |
| The IDs | `new_id()` makes a random ID | The ID of the database row |
| The customer | `customerId` is a Tasklist login | `customerId` is the ID of the Django user (section 5.3) |
| The configuration | One `.env` in `task1-workers/` | One `.env` for each container: the Camunda client, the database, the Stripe test keys and the mock switches. `.env.example` files only in git |
| The Camunda cluster | The shared module cluster | The module cluster if it is still available in TB2, otherwise Camunda 8 Run in Docker. `connection.py` already supports both (`ZEEBE_LOCAL`) |

### 5.3 The user tasks

The customers of Task 2 use the web application, not Camunda Tasklist.

**Proposal:** each customer page (amend the order, review the order, give payment details, retry or cancel) finds the open user task of the customer's instance and completes it through the Orchestration Cluster REST API, with the same variables as the Camunda Form. `scenarios.py` already completes these four tasks in this way. The Camunda Forms of these tasks stay in the models, as the record of the fields and as a fallback for tests in Tasklist.

The staff tasks of P07 stay in Tasklist, with their Camunda Forms.

## 6. Repository layout for Task 2

**Proposal:**

```
task1-bpmn/                 stays: the models, forms and DMN, and the Web Modeler Git sync folder
  strategic/  istar/  evaluation/
  operational/              deployed by Task 2 from here, with no copies
task1-workers/              moved to task2-system/workers/ after the Task 1 tag (git mv keeps the history)
task2-system/
  README.md
  integration-plan.md       this document
  docker-compose.yml        the four services, the workers, PostgreSQL, and Camunda 8 Run if needed
  .env.example
  services/
    catalogue/              Django project (F01): products, stock, reservations, food miles
    orders/                 Django project (F02): orders, producer orders, checkout
    payments/               Django project (F03): payments, splits, settlements, webhooks
    notifications/          Django project (E03): notification log
  web/                      the customer and producer pages
  workers/                  from task1-workers: handlers, service clients, mock clients, config, tests
  scripts/                  deploy.py, start.py, scenarios.py
diagrams/                   the component and service diagram (source file and export)
```

Rules for the layout:

1. Before the move, tag the Task 1 submission (for example `task1-submission`). The tag keeps the marked state of `task1-bpmn/` and `task1-workers/`.
2. The models stay in `task1-bpmn/operational/`, because the Web Modeler Git sync writes there. Copies in `task2-system/` would drift from the synced files.
3. A change to a model in TB2 goes through the Web Modeler and the Git sync, as in Task 1. Its design document is updated in the same pull request.
4. `workers/` keeps one module for each service client, so that the handlers depend on the client and not on the HTTP details.

## 7. Risks and open questions

### 7.1 Risks

| No. | Risk | Effect | Response |
|---|---|---|---|
| K1 | The module cluster is not available in TB2, or its version changes. The models are exported for 8.6 and the cluster runs 8.9 | Nothing deploys | Camunda 8 Run in Docker with `ZEEBE_LOCAL=1`. Check the models with `bpmnlint` for the target version |
| K2 | Four Django services are a lot of work for four members | The services are not finished | Build the catalogue and order services first (FN1), then the payment service (FN2), then P07. The fallback is one Django project with one app per service. Each app owns its tables and calls the others only through REST (I3), so it can be split later (Q-T2) |
| K3 | The Stripe webhook needs a public URL | The payment answer never reaches FN2 | The Stripe CLI forwards the webhook to the local container. The mock payment client stays for the demonstration |
| K4 | The data in the process variables and in the database disagree | A wrong order or payment status | The database is the record (I4). Each worker writes with an idempotency key (`orderId`, `paymentReference`), so a retried job does not write twice |
| K5 | A stock reservation expires during the payment, or a payment succeeds after the expiry (S1) | Stock sold twice, or a payment for stock that has gone | FN2 already has "Reservation expired" and the refund compensation. The catalogue service must refuse to sell an expired reservation and answer `STOCK_UPDATE_FAILED` |
| K6 | Personal and payment data show in Operate | A data protection risk | Process variables hold IDs and the values that the model needs. No card data and no bank account numbers (NFR01, NFR03) |
| K7 | A model changes in the Web Modeler, but not the handlers or the services | A job type with no worker, or a variable with no value | `check.py` checks that each job type has a handler. Run it in CI on each pull request |
| K8 | The stock service is not in the strategic model or in actors.md (process-order.md section 12) | The models disagree | Task 11.2 ([#177](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/177)) settles it. This plan treats it as part of the catalogue service (F01) |

### 7.2 Questions for the module team

| No. | Question | Effect |
|---|---|---|
| Q-T1 | What form do the Task 2 test cases take, and when do we receive them? Do they call the REST interfaces, the web pages or the processes? | It decides where the services need test hooks and test data |
| Q-T2 | Must each service be a separate Django project and container, or is one Django project with one app per service acceptable? | It decides the layout of `services/` and the size of the work (K2) |
| Q-T3 | Is the module's Camunda 8 cluster available in TB2? | It decides between the cluster and Camunda 8 Run (K1) |
| Q-T4 | Is it acceptable that customers complete the user tasks in our web pages through the Camunda API, and not in Tasklist? | It decides section 5.3 |
| Q-T5 | Are the notification service (E03) and the postcode distance service (E04) external providers, or part of our platform (Q3, A5)? | It decides whether the notification service is ours or an adapter |
| Q-T6 | Is P07 in the scope of Task 2? | It decides section 3.3 |

### 7.3 Questions for the group

| No. | Question |
|---|---|
| G1 | Do we agree the four services and their data (section 3)? |
| G2 | Do we agree the draft rules DR1 to DR7 of P07 before we build its workers? |
| G3 | Who owns each service in Sprint 1 of TB2? |

## 8. References

UWE Bristol (2026a) *Bristol Regional Food Network: digital marketplace* [Case study]. UFCFTR-30-3 Distributed and Enterprise Software Development. Unpublished. Copy in [case_study/Case Study - v2.pdf](../case_study/Case%20Study%20-%20v2.pdf).

UWE Bristol (2026c) *Assessment Task 1 brief* [Assessment brief]. UFCFTR-30-3 Distributed and Enterprise Software Development. Unpublished.
