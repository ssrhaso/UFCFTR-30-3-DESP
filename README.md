# UFCFTR-30-3 Distributed and Enterprise Software Development

This repository holds the group project for the Distributed and Enterprise Software Development module (UFCFTR-30-3) at UWE Bristol, 2026-27.

## Assessment tasks

| Task | Weight | Content | Due |
|---|---|---|---|
| Task 1 | 40% | Process modelling and automation for Use Case 2: i* SD and SR models, a strategic BPMN model, two operational BPMN models, two executable Camunda 8 processes with Camunda Forms and external job workers, and an evaluation of the legal, ethical and social responsibilities. Three sprint reviews and a demonstration in Camunda 8 | Thu 10 Dec 2026, before 14:00 (the link to this repository). Demonstration: Mon 25 Jan 2027 |
| Task 2 | 60% | System development with Django, Django REST Framework, Docker and a relational database, with an in-class demonstration | Last week of TB2 (week 37, w/c 26 Apr 2027) |

The team works in Scrum sprints, and the tutor acts as the customer. The operational BPMN models from Task 1 become microservices in the Task 2 system.

## Task 1 submission

The group works from Use Case 2, the customer multi-vendor order, checkout and payment ([use-case.md](requirements/scope/use-case.md)). The two major functionalities are FN1 P04 Process order and FN2 P05 Process payment ([functionalities.md](requirements/scope/functionalities.md)). The group also modelled P07 Settle producer payments, which pays the producers each week.

| Item of the brief | Files |
|---|---|
| i* Strategic Dependency (SD) and Strategic Rationale (SR) models | [istar-sd.pistar.txt](task1-bpmn/istar/istar-sd.pistar.txt) and [istar-sr.pistar.txt](task1-bpmn/istar/istar-sr.pistar.txt) (piStar, iStar 2.0), with the images [istar-sd.png](task1-bpmn/istar/istar-sd.png) and [istar-sr.png](task1-bpmn/istar/istar-sr.png). The elements and the tensions are in [model-content.md](task1-bpmn/istar/model-content.md). The notation and the mapping to the BPMN models are in the [i* README](task1-bpmn/istar/README.md) |
| Strategic BPMN model | [strategic.bpmn](task1-bpmn/strategic/strategic.bpmn), with the image [strategic.png](task1-bpmn/strategic/strategic.png) and the design decisions in the [strategic README](task1-bpmn/strategic/README.md) |
| Operational BPMN models and executable Camunda processes | FN1: [process-order.bpmn](task1-bpmn/operational/process-order.bpmn) (`process_order`), described in [process-order.md](task1-bpmn/operational/process-order.md). FN2: [process-payment.bpmn](task1-bpmn/operational/process-payment.bpmn) (`process_payment`), described in [process-payment.md](task1-bpmn/operational/process-payment.md). Extra: [settle-producer-payments.bpmn](task1-bpmn/operational/settle-producer-payments.bpmn) (`settle_producer_payments`), with the DMN table [payout-decision.dmn](task1-bpmn/operational/payout-decision.dmn), described in [settle-producer-payments.md](task1-bpmn/operational/settle-producer-payments.md) |
| Camunda Forms | FN1: [form-review-order.form](task1-bpmn/operational/form-review-order.form) and [form-amend-order.form](task1-bpmn/operational/form-amend-order.form). FN2: [payment-details.form](task1-bpmn/operational/payment-details.form) and [retry-or-cancel.form](task1-bpmn/operational/retry-or-cancel.form). P07: [approve-settlement-run.form](task1-bpmn/operational/approve-settlement-run.form), [chase-open-payouts.form](task1-bpmn/operational/chase-open-payouts.form) and [review-failed-payout.form](task1-bpmn/operational/review-failed-payout.form) |
| External job workers and services | [task1-workers/](task1-workers/): a handler for each job type, the mock stock, payment, notification and payout services, and the unit tests. Its [README](task1-workers/README.md) gives the setup and the table of the job types |
| Who does each activity | Section 3 of [process-order.md](task1-bpmn/operational/process-order.md) and of [process-payment.md](task1-bpmn/operational/process-payment.md), and section 2 of the [workers README](task1-workers/README.md#2-who-does-each-activity): the customer (user tasks in Tasklist), the process engine (gateways, timers and events), the job workers (service tasks) and the external services (mocks) |
| Test evidence | [test-runs.md](task1-workers/test-runs.md): the runs of FN1 and FN2 on the module cluster, with Operate screenshots. The Test mode cases of the Web Modeler are in [process-order tests.json](task1-bpmn/operational/process-order%20tests.json) and [process-payment tests.json](task1-bpmn/operational/process-payment%20tests.json) |
| Legal, ethical and social responsibilities (LESR) | [lesp-points.md](task1-bpmn/evaluation/lesp-points.md) identifies each point and links it to the actors, the requirements, the models and the code. [evaluation.md](task1-bpmn/evaluation/evaluation.md) evaluates how the design implements each point |
| Requirements and traceability | [traceability.md](requirements/traceability.md) links Use Case 2 to the i*, strategic, operational and Camunda models. The user stories are in [product-backlog.md](requirements/product-backlog.md), and the strategic analysis is in [requirements/strategic/](requirements/strategic/) |
| Task 2 readiness | [integration-plan.md](task2-system/integration-plan.md): how FN1 and FN2 become services of the Task 2 system |
| Project management | The [Task 1 board](https://github.com/users/ssrhaso/projects/4), the [merged pull requests](https://github.com/ssrhaso/UFCFTR-30-3-DESP/pulls?q=is%3Apr+is%3Amerged) and the sprint records in [sprints/](sprints/) |
| Contribution Matrix | [contribution-matrix-task1.docx](team/contribution-matrix-task1.docx) |

### Evidence for the Sprint 3 criteria

| Criterion | Evidence |
|---|---|
| End-to-end automation (30%) | FN1 starts FN2 with the message `g5-order-awaiting-payment` (section 9 of [process-order.md](task1-bpmn/operational/process-order.md)). Section 5 of [process-order.md](task1-bpmn/operational/process-order.md) and of [process-payment.md](task1-bpmn/operational/process-payment.md) gives the alternative and the exception paths. [test-runs.md](task1-workers/test-runs.md) records each path on the module cluster: O1 to O9 (FN1), P1 to P8 and W1 to W6 (FN2), and E1 to E4 and H5 (FN1 to FN2) |
| Forms and process implementation (15%) | The seven Camunda Forms in the table above, and the process variables that the Forms, the gateways and the workers use (section 6 of [process-order.md](task1-bpmn/operational/process-order.md) and of [process-payment.md](task1-bpmn/operational/process-payment.md)) |
| Service, interface and process integration (15%) | The job types with their inputs, outputs and errors (section 9 of the [workers README](task1-workers/README.md#9-job-types), and section 8 of [process-order.md](task1-bpmn/operational/process-order.md) and of [process-payment.md](task1-bpmn/operational/process-payment.md)). The messages with their correlation keys, the BPMN errors, the timers and the compensation of a payment (sections 7 and 8 of [process-payment.md](task1-bpmn/operational/process-payment.md)) |
| Model consistency and Task 2 readiness (15%) | [traceability.md](requirements/traceability.md), the mapping of the i* actors and tasks to the BPMN models (sections 6 and 8 of the [i* README](task1-bpmn/istar/README.md)), section 10 of [process-order.md](task1-bpmn/operational/process-order.md) and section 11 of [process-payment.md](task1-bpmn/operational/process-payment.md), the unit tests in [task1-workers/tests/](task1-workers/tests/), and [integration-plan.md](task2-system/integration-plan.md) |
| LESP evaluation (10%) | [lesp-points.md](task1-bpmn/evaluation/lesp-points.md) and [evaluation.md](task1-bpmn/evaluation/evaluation.md) |
| Demonstration and Q&A (15%) | The steps in the next section, and `python scenarios.py` for the paths that need no clicks |

### Run FN1 and FN2

The steps need Python and an API client of the module cluster (UWE Frenchay 2026, Camunda 8.9). Sections 4 to 7 of the [workers README](task1-workers/README.md) give the full steps and the other paths.

```
cd task1-workers
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env     # then enter the values of the API client
python deploy.py           # deploys FN1, FN2 and their four forms from origin/main
python worker.py order     # terminal 1: the FN1 job workers
python worker.py payment   # terminal 2: the FN2 job workers
python start.py order      # terminal 3: starts an order
```

Complete the user tasks in Tasklist, and follow the instances in Operate. FN1 starts FN2 with the message `g5-order-awaiting-payment` when the customer confirms the order. `python scenarios.py` runs the main paths of FN1 and FN2 with no clicks. `python check.py` and `python -m pytest` run the offline checks and the unit tests.

## Case study

The tutor's case study is the Bristol Regional Food Network, a digital marketplace that connects about forty local food producers with customers within twenty miles of Bristol city centre. The brief is in [case_study/](case_study/):

- [Case Study - v2.pdf](case_study/Case%20Study%20-%20v2.pdf): the background, the stakeholder requirements and the system requirements
- [Case_study.txt](case_study/Case_study.txt): Use Case 2, the customer multi-vendor order, checkout and payment process. It is the use case of Task 1 ([task 2.6](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/49))

The stakeholders are the producers (small and medium enterprises with mixed technical skills), three customer segments (young professionals and families, community groups, and independent restaurants and cafés) and the network itself, which takes a 5% commission on each order.

The system must provide:

- Product management: listings with a name, a description, a price and an availability timeframe, with seasonal inventory updates
- Browsing and search by category, with harvest dates, farm origin and seasonal availability
- Checkout for single-vendor and multi-vendor orders, with clear supplier, delivery and collection responsibilities
- Payment for single and multi-vendor orders, with the amount for each producer, the 5% commission, and weekly settlements with an audit trail
- Order visibility for the producers, with at least 48 hours of lead time
- Traceability: organic certification, allergen warnings, best-before dates, and records that link customers, products and producers
- Food miles from postcode distances, surplus produce discounts, and recipes, storage guidance and farm stories

Payments use a sandbox or simulated service only (Stripe test mode, PayPal sandbox, or a mock service in Docker). The case study forbids live payment systems and real financial data.

## How we work

The group tracks the work in GitHub Projects: [DESD Task 1: Process modelling and automation](https://github.com/users/ssrhaso/projects/4) and [DESD Task 2: System](https://github.com/users/ssrhaso/projects/5). Each figure has one parent issue, with one sub-issue (task) for each piece of work. Each task has one owner.

### Steps for each task

1. Assign the task to yourself, and set its status to In progress.
2. Create a branch from the task (Development > Create a branch).
3. Open a pull request. Name it after the task, for example `1.1 Identify the key actors, external organisations and services`, and put `Closes #<task number>` in the body. Set the task to In review.
4. At least 1 other member reviews and approves the pull request. Then merge it with a merge commit.

When the pull request merges, GitHub closes the task, and the board moves it to Done. The GitHub checks run only when a pull request is merged into `main`. They flag each merge that has no `Closes #<task number>`, no approval from another member, or a model that fails the BPMN lint. GitHub cannot block a merge on this plan, so check these rules before you merge.

The Task 1 board has one tab for each figure and one for the critical evaluation. Figure 1 is the strategic BPMN model, Figure 2 is the operational BPMN models and Figure 3 is the i* model. The critical evaluation is the fourth parent issue ([#50](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/50)). The tasks of each parent have numbers: 1.1, 1.2 and so on, and 4.1, 4.2 and so on for the evaluation. To add a task, open the parent, create a sub-issue with the "Task" template, and start its title with the next number of that parent.

### Definition of done

A task is done when all these conditions are true:

- The work is merged into `main` through a pull request that at least 1 other member approved.
- Each model has its source file and a `.png` or `.svg` export in the correct `task1-bpmn/` folder.
- Each operational model deploys and runs in Camunda 8.

## Key dates

| Date | Event |
|---|---|
| Wed 7 Oct 2026, 23:59 | Group formation form closes |
| Mon 12 Oct 2026 | Sprint 1 of Task 1 starts. Group membership becomes final. Each member must have Camunda 8 access |
| Thu 29 Oct 2026, 14:00 | Task 1 Sprint 1 Review due on Blackboard |
| Thu 19 Nov 2026, 14:00 | Task 1 Sprint 2 Review due on Blackboard |
| Thu 10 Dec 2026, before 14:00 | Task 1 deadline: the link to this repository on Blackboard (Sprint 3 Review). No late submission window |
| Mon 25 Jan 2027 | Task 1 demonstration in Camunda 8, with questions to each member. All members attend. The venue and the time are to be confirmed |
| Thu 4 Mar 2027, 14:01 | Task 2 Sprint 1 Review due on Blackboard |
| Thu 25 Mar 2027, 14:01 | Task 2 Sprint 2 Review due on Blackboard |
| Thu 13 May 2027, 14:01 (BST) | Task 2 Sprint 3 Review due on Blackboard |

## Repository layout

| Folder | Content |
|---|---|
| [lectures/](lectures/) | Module slides and practical sheets |
| [case_study/](case_study/) | The tutor's case study and the use cases |
| [team/](team/) | Members, roles, working arrangements and the skills inventory |
| [requirements/](requirements/) | Requirements, user stories and business analysis |
| [task1-bpmn/](task1-bpmn/) | Task 1: the strategic, operational and i* models, the Camunda Forms, and the evaluation |
| [task1-workers/](task1-workers/) | Task 1: the external job workers, the mock services, the tests and the test runs |
| [diagrams/](diagrams/) | Architecture, component, service, deployment and data diagrams |
| [sprints/](sprints/) | Sprint plans, stand-up notes and Sprint Reviews |
| [task2-system/](task2-system/) | Task 2: the Django system (from TB2), and the integration plan from Task 1 |
| [breif/](breif/) | The Task 1 brief |
| [.github/](.github/) | The issue and pull request templates, and the GitHub checks |
