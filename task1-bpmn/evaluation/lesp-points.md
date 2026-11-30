# Legal, ethical, social and professional points

**Authors:** Royden Dias, Hasaan Ahmad

**Status:** Initial Draft.

This table lists the legal, ethical, social and professional (LESP) points of the system (issue #181). Each row links a point to the actors, the requirements, the i* models, the BPMN models and the code, and names its source. The critical evaluation of each point follows in 12.2.

Source keys: CS is the case study (UWE Bristol, 2026a), with the page number. The actor IDs (A, E) are in [actors.md](../../requirements/strategic/actors.md), the requirement IDs (NFR, FR, B) are in [product-backlog.md](../../requirements/product-backlog.md), and the i* IDs (SD, CU, PR, NW, MP) and tensions (TN) are in [model-content.md](../istar/model-content.md). The files in `task1-workers/` are on the `6.1` branch until PR #186 is merged, so they are named in plain text, without links. The process IDs (P, F) are in [processes.md](../../requirements/strategic/processes.md), and the R and DS IDs are in [interactions.md](../../requirements/strategic/interactions.md).

## Points

| ID | Point | Category | Actor | Requirement and i* | Model element and code | Source |
|---|---|---|---|---|---|---|
| LP01 | The payment process attaches the customer's ID to every order. Even after an order finishes, that ID stays in Operate's history and a worker's log, keeping it on record for longer than the order requires. | Legal | A01 to A03 (data subjects), A05 (controller), E05 | NFR01, SD30, CU17, NW19, TN9 | [process-payment.bpmn](../operational/process-payment.bpmn): variable `customerId`; user tasks "Give payment details" and "Choose to retry or cancel" assigned to `=customerId`; the `notify-customer` worker in task1-workers/handlers.py logs `customerId` | UK GDPR, Arts 5(1)(c), 5(1)(e) and 25, as amended by the *Data (Use and Access) Act 2025* from 5 February 2026 (SI 2026/82) |
| LP02 | Rather than typing in card details, customers simply select a sandbox payment option, and a mock service takes the place of the payment provider. This means no real card data ever enters the system, but a live version would still need a compliant provider's hosted payment page. | Professional (legal) | A01 to A03, A05, E01 | NFR02, NFR03, SD06, CU17, MP16 helps MP30, TN6 | [payment-details.form](../operational/payment-details.form): `paymentMethod` is a sandbox method such as `pm_card_visa` or `pm_card_chargeDeclined`; service task `submit-payment`; the mock payment service in task1-workers/mock_services.py | PCI DSS v4.0.1 and SAQ A (PCI Security Standards Council, 2025); Stripe (no date b); BCS Code of Conduct, 1(a) (BCS, The Chartered Institute for IT, 2022) |
| LP03 | If a payment fails or the customer cancels, the process refunds any money taken and lets them know. Fresh produce carries no legal right to cancel once ordered, so the pre-payment review is the customer's main protection. | Legal | A01 to A03, A05, E01 | B11, B12, B17, NFR04, MP22, MP24, TN5 | [process-payment.bpmn](../operational/process-payment.bpmn): compensation task "Refund payment", "Tell the customer", end event "Order cancelled"; [retry-or-cancel.form](../operational/retry-or-cancel.form); runs P3 to P7 in task1-workers/test-runs.md | *Consumer Contracts (Information, Cancellation and Additional Charges) Regulations 2013*, regs 28(1)(c), 29(1), 30(3) and 34 |
| LP04 | Successful payments are logged for the weekly settlement and producers' tax records, whereas declined attempts are left out, despite NFR08 calling for every attempt to be recorded. Tax rules require keeping these records for years, while the UK GDPR expects data to be kept to a minimum and held for no longer than necessary. | Legal (ethical) | A04, A05, E05, E06 | NFR08, SD18, NW19, MP20 makes MP32, PR14, TN9 | [process-payment.bpmn](../operational/process-payment.bpmn): "Record payment for settlement" (`record-payment`) stores `paymentReference` and `paymentSplit`; a decline only adds 1 to `declineCount`. [settle-producer-payments.bpmn](../operational/settle-producer-payments.bpmn): each producer's balance and statement | *Platform Operators (Due Diligence and Reporting Requirements) Regulations 2023*; HM Revenue & Customs (no date); GOV.UK (no date a; no date b); UK GDPR, Arts 5(1)(e) and 6(1)(c) |
| LP05 | Every customer form asks just one question with plain text labels, but they run in Camunda Tasklist, which real customers would not use. The customer screens in Task 2 must comply with the Equality Act and WCAG 2.2. | Social (legal) | A01 to A03, A05 | NFR10, CU13, MP29 | [payment-details.form](../operational/payment-details.form), [retry-or-cancel.form](../operational/retry-or-cancel.form), [form-review-order.form](../operational/form-review-order.form) | *Equality Act 2010*, ss. 20 and 29; WCAG 2.2 (W3C, 2024) |
| LP06 | The payment test evidence notes that for runs P1 to P8, the service tasks and messages were completed manually in Test mode because the workers were not in place yet. Re-runs using the workers are still listed as outstanding. | Professional | The group, A05 | NFR11 | task1-workers/test-runs.md, section "FN2 Process payment": Method, and runs P1 to P8 with instance keys and Operate screenshots | BCS Code of Conduct, 2(e) and 3(e) (BCS, The Chartered Institute for IT, 2022) |
| LP07 | Every producer pays the same 5% commission on each order, also on surplus items that are already discounted. The rate is fixed as `0.95` in a FEEL expression, so a change of rate needs a new deployment. Neither the models nor the code record an effective date for the rate or a notice to producers, which the platform-to-business rules require before a change of terms. | Ethical (legal) | A04 (producers), A05 | FR14, FR16, NFR05, B13, SD19, SD21, NW04 hurts NW11, PR10 hurts PR12, TN1 | [process-payment.bpmn](../operational/process-payment.bpmn): script task "Calculate producer amounts and commission" sets `paymentSplit`: each producer amount is `round half up(p.subtotal * 0.95, 2)`, and the commission is the rest of `orderTotal`. Runs P1 and P8 in task1-workers/test-runs.md show that the parts add up to the total. [settle-producer-payments.bpmn](../operational/settle-producer-payments.bpmn): "Send the weekly statements" (M10) shows each producer the deduction | CS p. 2; *Regulation (EU) 2019/1150* (platform-to-business), Arts 2(2), 3(1)(a) and 3(2): plain terms, and at least 15 days' notice of a change |
| LP08 | The technical skills of producers vary considerably, and some spend about fifteen hours each week on customer communication (CS p. 1). In FN1 and FN2, a producer has no user task and only receives the order notification. If the notification fails, the network admin contacts the producer by hand. FN1 still depends on producers keeping their stock accurate online, so the Task 2 producer screens must not need technical training. | Social | A04, A05, E03 | NFR10, SD12, SD14, SD16, PR05 hurts PR11, TN2 | [process-payment.bpmn](../operational/process-payment.bpmn): the Producer pool has no user task; service task "Notify producer" (MP19) in the multi-instance sub-process "Notify each producer", and "Record failed notification". [process-order.bpmn](../operational/process-order.bpmn): "Check stock" (`check-stock`) uses the stock levels that producers keep (SD12) | CS p. 1; BCS Code of Conduct, 1(d) (BCS, The Chartered Institute for IT, 2022); Department for Science, Innovation and Technology (2025) |
| LP09 | The surplus discount supports the aim of the case study to reduce food waste. In the code the discount is a fixed 10% mock rate, but the strategic model says that the producer sets it (P10). The commission is 5% of the discounted subtotal, so the producer carries 95% of each discount. In run O1, the surplus sourdough costs £4.05 instead of £4.50. Under the FN2 split, Harbourside Bakery then receives £3.85 instead of £4.28. | Ethical (social) | A01 to A03, A04, A05 | FR19, R15, DS4, SD42, NW16 helps NW12, PR12 | [process-order.bpmn](../operational/process-order.bpmn): service task "Calculate order total with surplus discounts" (`calculate-order-total`); `SURPLUS_DISCOUNT` (0.10, "mock rate for R15") in task1-workers/mock_services.py, applied in task1-workers/handlers.py. [process-payment.bpmn](../operational/process-payment.bpmn): "Calculate producer amounts and commission" | CS p. 2; United Nations (no date), target 12.3; BCS Code of Conduct, 1(a) (BCS, The Chartered Institute for IT, 2022) |
| LP10 | When an item is unavailable, "Find substitutes from other producers" offers a similar product from a different producer. The Form shows only its name, producer and price, with no allergen information, and the customer accepts it with one tick. For food sold at a distance, the allergen information must be available before the purchase is concluded. | Legal | A01 to A03, A04, A05 | FR02, SD02, SD08, CU08, MP07, B02, DS1 | [process-order.bpmn](../operational/process-order.bpmn): service task "Find substitutes from other producers" (`find-substitutes`) and user task "Amend order or cancel". [form-amend-order.form](../operational/form-amend-order.form): checklist `acceptedSubstitutes`, labelled with the product name, the producer and the price only. Since `0275c8f`, each substitute carries `allergenInfo` (for example "Allergens: gluten (rye), sesame"), but the Form label does not show it yet. In run O2 (task1-workers/test-runs.md), the customer accepts "Dark rye loaf from Mill Lane Bakery" for a rye loaf from Harbourside Bakery, with no allergen information | CS p. 2; *Regulation (EU) No 1169/2011*, Arts 9(1)(c), 14(1) and 14(2); *Food Information Regulations 2014* (SI 2014/1855) |
| LP11 | All groups of the module share one Camunda cluster, and a job type such as `check-stock` is not unique to one group. In the first attempts of O7 and O8, a worker that is not ours completed some of our `check-stock` jobs: it set the variables `stockOk` and `shortItems`, which our code does not use. Our workers could equally complete the jobs of other groups. The group recorded these runs as not valid, and gave the FN2 job types the prefix `g5-`. The FN1 job types still use the plain names. The API client secret stays in `.env`, which Git ignores. | Professional | The group, the other groups on the cluster, A05 | NFR11, NFR12, NFR13 | task1-workers/test-runs.md: runs O7 and O8 (first attempts 2251799869584123 and 6755399496456546) and "Known issues"; `FN2_PREFIX` in task1-workers/handlers.py (commit `2033ddc`), and `python worker.py payment` serves only the `g5-` job types; task1-workers/.env.example, with no secret values | BCS Code of Conduct, 1(a), 2(f) and 3(a) (BCS, The Chartered Institute for IT, 2022) |

## Candidates that do not apply

Each candidate in issue #181 applies and has a row above: data protection (LP01, LP04), payment rules and the sandbox limit (LP02), consumer rights (LP03), accessibility (LP05), professional practice (LP06, LP11), commission fairness (LP07), digital inclusion (LP08), food waste and surplus pricing (LP09), and allergen and food information (LP10). The group also checked the candidates below, which do not apply to the Task 1 models, or apply only if the design changes.

| Candidate | Verdict | Reason | Related |
|---|---|---|---|
| Groceries Supply Code of Practice | Does not apply | This code only covers CMA-designated grocery retailers with a UK turnover over £1 billion (Groceries Code Adjudicator, no date). As the network (A05) is a small community initiative, it is not covered, though the code's fair-dealing principles remain a useful benchmark for the commission. | LP07 |
| *Public Sector Bodies (Websites and Mobile Applications) (No. 2) Accessibility Regulations 2018* | Does not apply | These regulations only cover public sector bodies. Because the network (A05) is a community initiative, its accessibility duties come under the *Equality Act 2010* instead. | LP05 |
| European Accessibility Act (Directive (EU) 2019/882) | Does not apply | This is an EU law for products and services sold to consumers in EU member states. Since the network (A05) only sells within 20 miles of Bristol, it is not covered by this directive. | LP05 |
| EU AI Act (Regulation (EU) 2024/1689) | Does not apply | The system contains no AI components and is not placed on the EU market. The group's own use of AI tools is a matter of professional practice instead. | LP11 |
| *Payment Services Regulations 2017* | Avoided by design | If the network were to collect customer funds directly and hold them until the weekly settlement (P07), it could be classed as providing a payment service. The commercial agent exclusion only applies to businesses acting for one side, meaning that acting for both would likely require FCA authorisation (Financial Conduct Authority, no date). Instead, Task 2 should use a regulated payment provider (E01) to split each payment and pay the producers. | LP04, [settle-producer-payments.bpmn](../operational/settle-producer-payments.bpmn) |
| *Online Safety Act 2023* | Not in Task 1, check in Task 2 | Ofcom lists online marketplaces among user-to-user services (Ofcom, 2025). FN1 and FN2 do not contain any user content, though producer listings (FR02) and any customer reviews in Task 2 could bring the network into scope. | FR02 |

## References

BCS, The Chartered Institute for IT (2022) *BCS Code of Conduct*. Available at: https://www.bcs.org/media/2211/bcs-code-of-conduct.pdf (Accessed: 23 November 2026).

*Consumer Contracts (Information, Cancellation and Additional Charges) Regulations 2013* (SI 2013/3134). Available at: https://www.legislation.gov.uk/uksi/2013/3134/contents (Accessed: 24 November 2026).

*Data (Use and Access) Act 2025*, c. 18. Available at: https://www.legislation.gov.uk/ukpga/2025/18/contents (Accessed: 24 November 2026).

*Data (Use and Access) Act 2025 (Commencement No. 6 and Transitional and Saving Provisions) Regulations 2026* (SI 2026/82). Available at: https://www.legislation.gov.uk/uksi/2026/82 (Accessed: 23 November 2026).

Department for Science, Innovation and Technology (2025) *Digital Inclusion Action Plan: First Steps* (CP 1267). Available at: https://www.gov.uk/government/publications/digital-inclusion-action-plan-first-steps (Accessed: 29 November 2026).

*Directive (EU) 2019/882 of the European Parliament and of the Council of 17 April 2019 on the accessibility requirements for products and services*. Available at: https://eur-lex.europa.eu/eli/dir/2019/882/oj (Accessed: 27 November 2026).

*Equality Act 2010*, c. 15. Available at: https://www.legislation.gov.uk/ukpga/2010/15/contents (Accessed: 25 November 2026).

Financial Conduct Authority (no date) *Commercial agent exclusion (CAE)*. Available at: https://www.fca.org.uk/firms/commercial-agent-exclusion-cae (Accessed: 27 November 2026).

*Food Information Regulations 2014* (SI 2014/1855). Available at: https://www.legislation.gov.uk/uksi/2014/1855/contents (Accessed: 29 November 2026).

GOV.UK (no date a) *Business records if you're self-employed: how long to keep your records*. Available at: https://www.gov.uk/self-employed-records/how-long-to-keep-your-records (Accessed: 28 November 2026).

GOV.UK (no date b) *Running a limited company: company and accounting records*. Available at: https://www.gov.uk/running-a-limited-company/company-and-accounting-records (Accessed: 25 November 2026).

Groceries Code Adjudicator (no date) *About us*. Available at: https://www.gov.uk/government/organisations/groceries-code-adjudicator/about (Accessed: 27 November 2026).

HM Revenue & Customs (no date) *Selling goods or services on a digital platform*. Available at: https://www.gov.uk/guidance/selling-goods-or-services-on-a-digital-platform (Accessed: 24 November 2026).

Ofcom (2025) *Online safety rules: what you need to know*. Available at: https://www.ofcom.org.uk/online-safety/illegal-and-harmful-content/online-safety-rules-what-you-need-to-know (Accessed: 28 November 2026).

*Online Safety Act 2023*, c. 50. Available at: https://www.legislation.gov.uk/ukpga/2023/50/contents (Accessed: 27 November 2026).

*Payment Services Regulations 2017* (SI 2017/752). Available at: https://www.legislation.gov.uk/uksi/2017/752/contents (Accessed: 28 November 2026).

PCI Security Standards Council (2025) *How does an e-commerce merchant meet the SAQ A eligibility criteria for scripts? (FAQ 1588)*. Available at: https://www.pcisecuritystandards.org/faqs/1588/ (Accessed: 25 November 2026).

*Platform Operators (Due Diligence and Reporting Requirements) Regulations 2023* (SI 2023/817). Available at: https://www.legislation.gov.uk/uksi/2023/817/contents (Accessed: 26 November 2026).

*Public Sector Bodies (Websites and Mobile Applications) (No. 2) Accessibility Regulations 2018* (SI 2018/952). Available at: https://www.legislation.gov.uk/uksi/2018/952/contents (Accessed: 28 November 2026).

*Regulation (EU) 2016/679 (United Kingdom General Data Protection Regulation)*. Available at: https://www.legislation.gov.uk/eur/2016/679/contents (Accessed: 26 November 2026).

*Regulation (EU) 2019/1150 of the European Parliament and of the Council of 20 June 2019 on promoting fairness and transparency for business users of online intermediation services*. Available at: https://www.legislation.gov.uk/eur/2019/1150/contents (Accessed: 29 November 2026).

*Regulation (EU) 2024/1689 of the European Parliament and of the Council of 13 June 2024 laying down harmonised rules on artificial intelligence (Artificial Intelligence Act)*. Available at: https://eur-lex.europa.eu/eli/reg/2024/1689/oj (Accessed: 28 November 2026).

*Regulation (EU) No 1169/2011 of the European Parliament and of the Council of 25 October 2011 on the provision of food information to consumers*. Available at: https://www.legislation.gov.uk/eur/2011/1169/contents (Accessed: 29 November 2026).

Stripe (no date b) *Testing*. Available at: https://docs.stripe.com/testing (Accessed: 28 November 2026).

United Nations (no date) *Goal 12: Ensure sustainable consumption and production patterns*. Available at: https://sdgs.un.org/goals/goal12 (Accessed: 29 November 2026).

UWE Bristol (2026a) *Bristol Regional Food Network: digital marketplace* [Case study]. UFCFTR-30-3 Distributed and Enterprise Software Development. Unpublished. Copy in [case_study/Case Study - v2.pdf](../../case_study/Case%20Study%20-%20v2.pdf).

W3C (2024) *Web Content Accessibility Guidelines (WCAG) 2.2*. W3C Recommendation, 12 December 2024. Available at: https://www.w3.org/TR/WCAG22/ (Accessed: 27 November 2026).