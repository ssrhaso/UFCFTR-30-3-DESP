# Legal, ethical, social and professional points

**Authors:** Royden Dias, Hasaan Ahmad

**Status:** Initial Draft.

This table lists the legal, ethical, social and professional (LESP) points of the system (issue #181). Each row links a point to the actors, the requirements, the i* models, the BPMN models and the code, and names its source. The critical evaluation of each point follows in 12.2.

Source keys: CS is the case study (UWE Bristol, 2026a), with the page number. The actor IDs (A, E) are in [actors.md](../../requirements/strategic/actors.md), the requirement IDs (NFR, FR, B) are in [product-backlog.md](../../requirements/product-backlog.md), and the i* IDs (SD, CU, PR, NW, MP) and tensions (TN) are in [model-content.md](../istar/model-content.md). The files in `task1-workers/` are on the `6.1` branch until PR #186 is merged, so they are named in plain text, without links.

## Points

| ID | Point | Category | Actor | Requirement and i* | Model element and code | Source |
|---|---|---|---|---|---|---|
| LP01 | The payment process attaches the customer's ID to every order. Even after an order finishes, that ID stays in Operate's history and a worker's log, keeping it on record for longer than the order requires. | Legal | A01 to A03 (data subjects), A05 (controller), E05 | NFR01, SD30, CU17, NW19, TN9 | [process-payment.bpmn](../operational/process-payment.bpmn): variable `customerId`; user tasks "Give payment details" and "Choose to retry or cancel" assigned to `=customerId`; the `notify-customer` worker in task1-workers/handlers.py logs `customerId` | UK GDPR, Arts 5(1)(c), 5(1)(e) and 25, as amended by the *Data (Use and Access) Act 2025* from 5 February 2026 (SI 2026/82) |
| LP02 | Rather than typing in card details, customers simply select a sandbox payment option, and a mock service takes the place of the payment provider. This means no real card data ever enters the system, but a live version would still need a compliant provider's hosted payment page. | Professional (legal) | A01 to A03, A05, E01 | NFR02, NFR03, SD06, CU17, MP16 helps MP30, TN6 | [payment-details.form](../operational/payment-details.form): `paymentMethod` is a sandbox method such as `pm_card_visa` or `pm_card_chargeDeclined`; service task `submit-payment`; the mock payment service in task1-workers/mock_services.py | PCI DSS v4.0.1 and SAQ A (PCI Security Standards Council, 2025); Stripe (no date b); BCS Code of Conduct, 1(a) (BCS, The Chartered Institute for IT, 2022) |
| LP03 | If a payment fails or the customer cancels, the process refunds any money taken and lets them know. Fresh produce carries no legal right to cancel once ordered, so the pre-payment review is the customer's main protection. | Legal | A01 to A03, A05, E01 | B11, B12, B17, NFR04, MP22, MP24, TN5 | [process-payment.bpmn](../operational/process-payment.bpmn): compensation task "Refund payment", "Tell the customer", end event "Order cancelled"; [retry-or-cancel.form](../operational/retry-or-cancel.form); runs P3 to P7 in task1-workers/test-runs.md | *Consumer Contracts (Information, Cancellation and Additional Charges) Regulations 2013*, regs 28(1)(c), 29(1), 30(3) and 34 |
| LP04 | Successful payments are logged for the weekly settlement and producers' tax records, whereas declined attempts are left out, despite NFR08 calling for every attempt to be recorded. Tax rules require keeping these records for years, while the UK GDPR expects data to be kept to a minimum and held for no longer than necessary. | Legal (ethical) | A04, A05, E05, E06 | NFR08, SD18, NW19, MP20 makes MP32, PR14, TN9 | [process-payment.bpmn](../operational/process-payment.bpmn): "Record payment for settlement" (`record-payment`) stores `paymentReference` and `paymentSplit`; a decline only adds 1 to `declineCount`. [settle-producer-payments.bpmn](../operational/settle-producer-payments.bpmn): each producer's balance and statement | *Platform Operators (Due Diligence and Reporting Requirements) Regulations 2023*; HM Revenue & Customs (no date); GOV.UK (no date a; no date b); UK GDPR, Arts 5(1)(e) and 6(1)(c) |
| LP05 | Every customer form asks just one question with plain text labels, but they run in Camunda Tasklist, which real customers would not use. The customer screens in Task 2 must comply with the Equality Act and WCAG 2.2. | Social (legal) | A01 to A03, A05 | NFR10, CU13, MP29 | [payment-details.form](../operational/payment-details.form), [retry-or-cancel.form](../operational/retry-or-cancel.form), [form-review-order.form](../operational/form-review-order.form) | *Equality Act 2010*, ss. 20 and 29; WCAG 2.2 (W3C, 2024) |
| LP06 | The payment test evidence notes that for runs P1 to P8, the service tasks and messages were completed manually in Test mode because the workers were not in place yet. Re-runs using the workers are still listed as outstanding. | Professional | The group, A05 | NFR11 | task1-workers/test-runs.md, section "FN2 Process payment": Method, and runs P1 to P8 with instance keys and Operate screenshots | BCS Code of Conduct, 2(e) and 3(e) (BCS, The Chartered Institute for IT, 2022) |

## Candidates that do not apply

## References

BCS, The Chartered Institute for IT (2022) *BCS Code of Conduct*. Available at: https://www.bcs.org/media/2211/bcs-code-of-conduct.pdf (Accessed: 23 November 2026).

*Consumer Contracts (Information, Cancellation and Additional Charges) Regulations 2013* (SI 2013/3134). Available at: https://www.legislation.gov.uk/uksi/2013/3134/contents (Accessed: 24 November 2026).

*Data (Use and Access) Act 2025*, c. 18. Available at: https://www.legislation.gov.uk/ukpga/2025/18/contents (Accessed: 24 November 2026).

*Data (Use and Access) Act 2025 (Commencement No. 6 and Transitional and Saving Provisions) Regulations 2026* (SI 2026/82). Available at: https://www.legislation.gov.uk/uksi/2026/82 (Accessed: 23 November 2026).

*Equality Act 2010*, c. 15. Available at: https://www.legislation.gov.uk/ukpga/2010/15/contents (Accessed: 25 November 2026).

GOV.UK (no date a) *Business records if you're self-employed: how long to keep your records*. Available at: https://www.gov.uk/self-employed-records/how-long-to-keep-your-records (Accessed: 28 November 2026).

GOV.UK (no date b) *Running a limited company: company and accounting records*. Available at: https://www.gov.uk/running-a-limited-company/company-and-accounting-records (Accessed: 25 November 2026).

HM Revenue & Customs (no date) *Selling goods or services on a digital platform*. Available at: https://www.gov.uk/guidance/selling-goods-or-services-on-a-digital-platform (Accessed: 24 November 2026).

PCI Security Standards Council (2025) *How does an e-commerce merchant meet the SAQ A eligibility criteria for scripts? (FAQ 1588)*. Available at: https://www.pcisecuritystandards.org/faqs/1588/ (Accessed: 25 November 2026).

*Platform Operators (Due Diligence and Reporting Requirements) Regulations 2023* (SI 2023/817). Available at: https://www.legislation.gov.uk/uksi/2023/817/contents (Accessed: 26 November 2026).

*Regulation (EU) 2016/679 (United Kingdom General Data Protection Regulation)*. Available at: https://www.legislation.gov.uk/eur/2016/679/contents (Accessed: 26 November 2026).

Stripe (no date b) *Testing*. Available at: https://docs.stripe.com/testing (Accessed: 28 November 2026).

UWE Bristol (2026a) *Bristol Regional Food Network: digital marketplace* [Case study]. UFCFTR-30-3 Distributed and Enterprise Software Development. Unpublished. Copy in [case_study/Case Study - v2.pdf](../../case_study/Case%20Study%20-%20v2.pdf).

W3C (2024) *Web Content Accessibility Guidelines (WCAG) 2.2*. W3C Recommendation, 12 December 2024. Available at: https://www.w3.org/TR/WCAG22/ (Accessed: 27 November 2026).