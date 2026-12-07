# Critical evaluation of the legal, ethical, social and professional points

**Authors:** Royden Dias (LP01 to LP06), Hasaan Ahmad (LP07 to LP11)

**Status:** Task 1 submission version.

This file evaluates each point of [lesp-points.md](lesp-points.md) (issue #182). Each entry gives the issue, its links to the requirements, the models and the code, the effect on the design, a critical view and the sources.

## LP01 Customer data in the payment process (legal)

**Issue.** FN2 stores the customer's ID alongside every order, and that ID outlives the order itself. Under the UK GDPR, any identifier that points to a person counts as personal data (Art. 4(1)). This affects every customer (A01 to A03), the network acting as controller (A05) and the regulator (E05).

**Links.** NFR01; SD30 Personal data protected and CU17 Safe payment and personal data; NW19; tension TN9. Within FN2, `customerId` is a start variable, and the user tasks "Give payment details" and "Choose to retry or cancel" are assigned to `=customerId`. In `handlers.py`, `g5-notify-customer` writes `customerId` into the worker log, while Operate retains the variables for each finished instance.

**Design.** The group restricted personal data in FN2 to a single ID. No FN2 variable holds a name, an address or card details (the card data check is in `test-runs.md`). Keeping the ID is necessary because Tasklist uses it to assign payment tasks to the right customer. In the tests, `CUSTOMER_ID` is the Camunda login of whichever member runs them, set in a `.env` file that Git ignores.

**Critical view.** Data minimisation holds for the process variables, but not for storage. Nothing in the models or codebase specifies how long the worker logs and Operate history keep the ID, leaving the group unable to demonstrate storage limitation (Art. 5(1)(e)). The log entry only needs the message, not the ID. During testing, team members' own logins also sit in the history of a cluster shared by all groups (LP11). Data protection by design (Art. 25) means Task 2 should mask the ID in logs and set a retention period for process history. That takes extra effort (TN9), yet building it in now is far cheaper than adding it later.

**Sources.** UK GDPR, Arts 4(1), 5(1)(c), 5(1)(e) and 25, as amended by the *Data (Use and Access) Act 2025* (SI 2026/82).

## LP02 Card data kept out of the system (professional, legal)

**Issue.** A real checkout handles card data, which brings PCI DSS into scope. Task 1 needs to demonstrate every payment path without keeping card data in the models, code or repository. This affects customers (A01 to A03), the network (A05) and the payment service (E01).

**Links.** NFR02 and NFR03; SD06 and CU17; MP16 helps MP30; tension TN6. The `payment-details` Form offers four sandbox options, such as "Sandbox card: the payment succeeds", and stores only the method ID in `paymentMethod`. `g5-submit-payment` passes that ID to the mock payment service in `mock_services.py`, which responds as the sandbox would.

**Design.** The group used sandbox methods rather than card numbers, following Stripe's advice even for testing. No Form, variable or worker holds card data (checked in `test-runs.md`). Including two extra methods allows the demo to show the unavailable and no-answer paths (W4, W5).

**Critical view.** Using a sandbox keeps card data out of Task 1, but it also hides the complexity of a live payment. A real checkout needs the provider's hosted payment page so the network can stay within SAQ A, alongside webhooks to handle responses, as proposed in the Task 2 integration plan (#190). Customers then leave the site to pay and may need to confirm with their bank, slowing down checkout (TN6). FN2 also accepts any `payment-confirmed` message carrying the right order ID, so Task 2 must verify that every response genuinely comes from the provider. Under BCS 3(e), the group should state plainly during the demo that no real payment was tested.

**Sources.** PCI Security Standards Council (2025); Stripe (no date); BCS Code of Conduct, 1(a) and 3(e) (BCS, The Chartered Institute for IT, 2022).

## LP03 Cancellation and refunds (legal)

**Issue.** A payment can end without an order being placed: the customer cancels, the decline limit is reached, the service is unavailable or fails to respond, or the reservation expires. Any money taken must be returned to the customer. Once an order is placed, consumer law grants a right to cancel, though not for fresh produce. This affects customers (A01 to A03), the network (A05) and the payment service (E01).

**Links.** B11, B12 and B17; NFR04; MP22 and MP24; tension TN5; SD44 Retry or cancel after decline in #187. In FN2, the compensation task "Refund payment" refunds each request that reached the service, while "Tell the customer" explains the outcome. The `retry-or-cancel` Form displays the declined attempts, such as 1 of 3.

**Design.** No path ending without an order keeps the customer's money. The refunds match the requests made: none in P5, two in P6 and one in P7. Using the workers, W3 to W6 and H1 followed the same paths. After a decline, the customer decides whether to retry or cancel rather than the system making that choice for them.

**Critical view.** FN2 ends at "Order confirmed", meaning no model covers cancellation once an order is placed. That is lawful for fresh produce, which deteriorates rapidly (reg. 28(1)(c)), but not for items like jam or honey in the same basket: customers can cancel those within 14 days of delivery and must be refunded within 14 days (regs 29(1), 30(3) and 34). Task 2 needs a cancellation rule for each product alongside a process for handling later cancellations. Until then, the FN1 review and the 48-hour lead time serve as the customer's main protection, so the review screen should display the cancellation rules before the customer confirms.

**Sources.** *Consumer Contracts (Information, Cancellation and Additional Charges) Regulations 2013*, regs 28(1)(c), 29(1), 30(3) and 34.

## LP04 Audit trail against keeping less data (legal, ethical)

**Issue.** The network must keep payment records for the weekly settlement and for tax, while NFR08 requires a record of every payment attempt. At the same time, the UK GDPR expects personal data to be kept to a minimum and held for no longer than necessary. This affects producers (A04), the network (A05), the regulator (E05) and the tax authority (E06).

**Links.** NFR08; SD18, NW19, and MP20 makes MP32; PR14; tension TN9. In FN2, "Record payment for settlement" (`g5-record-payment`) stores `paymentReference` and `paymentSplit` after a successful payment, while `g5-submit-payment` adds each attempt that reaches the service, including declines, to `payment_attempts` in `handlers.py`. In P07, "Record the payout attempt" and "Record the settlement run" write to DS3.

**Design.** The records store references and amounts rather than names or card details. Any request that never reaches the service is not recorded, as nothing was charged and there is nothing to refund (as noted in `handlers.py`).

**Critical view.** NFR08 is currently met only in memory. Because `payment_attempts` is a Python list, the record of declines is lost whenever the worker stops, and no model element stores a declined attempt. HMRC requires business records to be kept for at least 5 years (for the self-employed) or 6 years (for companies). Platforms must also report sellers' income every January unless a seller makes fewer than 30 sales and receives under €2,000. While these rules justify retaining payment records (Art. 6(1)(c)), no model or document defines a retention period, leaving Art. 5(1)(e) unaddressed. Task 2 needs a database table of attempts with a fixed retention period, relying on references rather than personal details.

**Sources.** *Platform Operators (Due Diligence and Reporting Requirements) Regulations 2023*; HM Revenue & Customs (no date); GOV.UK (no date a; no date b); UK GDPR, Arts 5(1)(e) and 6(1)(c).

## LP05 Accessible forms (social, legal)

**Issue.** Customers make every payment decision on a Form. Anyone using a screen reader or keyboard navigation, or needing extra time, must be able to complete it. This affects customers (A01 to A03) and the network (A05), which carries a legal duty to make reasonable adjustments.

**Links.** NFR10; CU13 Convenience and MP29 Quick checkout. This covers the `payment-details` and `retry-or-cancel` Forms, along with FN1's `form-review-order`. The stock hold lasts 15 minutes (`HOLD_MINUTES`), with a reminder 5 minutes before it expires (`REMINDER_MINUTES_BEFORE`). When the hold expires, "Stock hold expired" ends the review in FN1, and "Reservation expired" ends the payment in FN2 (P7, H1).

**Design.** Each Form asks a single question and provides a clear text label for every option, such as "Cancel the order". The retry Form also displays how many declines have occurred so far.

**Critical view.** The Forms currently run in Camunda Tasklist, which real customers would never use, and `test-runs.md` records no testing with a screen reader or keyboard. As a result, Task 1 cannot claim WCAG 2.2 AA compliance. The time limit presents a bigger gap: the hold cancels the order after 15 minutes, and the reminder offers no way to extend it. WCAG 2.2 success criterion 2.2.1 requires that users be able to turn off, adjust or extend such limits, and disabled customers who need extra time are owed reasonable adjustments under the Equality Act (ss. 20 and 29). However, offering an extension ties up stock for longer at the expense of other buyers (TN3), so Task 2 will need to balance both priorities.

**Sources.** *Equality Act 2010*, ss. 20 and 29; WCAG 2.2, success criterion 2.2.1 (W3C, 2024).

## LP06 Honest test evidence (professional)

**Issue.** Markers judge the processes partly from `test-runs.md`, so the evidence must clearly show what actually ran and how. This affects both the group and the client (A05), who rely on these tests.

**Links.** NFR11; the definition of done for #175. In `test-runs.md`: the FN2 Method, runs P1 to P8, runs H1 to H5, and "Runs with scenarios.py" (E1 to E4, W1 to W6), alongside `scenarios.py` and `check.py`.

**Design.** The group kept the two types of runs separate. P1 to P8 were completed by hand in Test mode because the workers did not exist yet, as noted in the Method. Each has both an Operate and a Test mode screenshot, and all eight are saved as Test mode cases. The group later ran the same paths using the workers (W1 to W6, H1), while `check.py` verifies the rounding for P8 offline.

**Critical view.** The evidence is honest, yet uneven. The worker runs record only a process instance key, which opens a run in Operate only for someone with cluster access and while history is retained, meaning a marker cannot check it later. Both the file itself and #175 ask for an Operate screenshot for every run. Before submission, the group should either add screenshots for the worker runs or explain in #175 why the keys are enough. BCS 3(e) forbids misrepresenting how a system performs, while 2(e) expects members to accept honest criticism of their work.

**Sources.** BCS Code of Conduct, 2(e) and 3(e) (BCS, The Chartered Institute for IT, 2022).

## LP07 Fairness of the 5% commission (ethical, legal)

**Issue.** The network takes 5% of every order, also of surplus items that are already discounted. It affects every producer (A04), most of all the small producers.

**Links.** FR14, FR16 and NFR05; SD19 and the business rules resource SD21; tension TN1 (NW04 helps NW10 and hurts NW11, PR10 hurts PR12). In FN2, the script task "Calculate producer amounts and commission" sets `paymentSplit`: each producer amount is `round half up(p.subtotal * 0.95, 2)`, and the commission is the rest of `orderTotal`. In P07, the DMN table "Decide the payout" carries a net amount below £5.00 over to the next week.

**Design.** The group made the commission exact and visible. The parts always add up to the total (runs P1 and P8). The settlement data holds the gross amount, the commission and the net amount of each producer for the weekly statement (M10). Task 2 must keep the rate as data with an effective date, not as the literal `0.95`, and must notify producers before a change of rate.

**Critical view.** The commission is the only income of the network in the case study, so the group can manage TN1 but cannot remove it. A flat rate is transparent, but it takes the same share from a small producer as from a large farm. The £5.00 minimum payout reduces payment costs, but a small producer waits longer for its money. The platform-to-business rules require plain terms and at least 15 days' notice of a change, but no model and no code records when a rate starts.

**Sources.** UWE Bristol (2026a), p. 2; *Regulation (EU) 2019/1150*, Arts 2(2), 3(1)(a) and 3(2).

## LP08 Digital inclusion of producers (social)

**Issue.** The technical capabilities of producers vary considerably. Some spend about fifteen hours each week on customer communication, and some lack advanced technical expertise (UWE Bristol, 2026a, p. 1). The system must not exclude these producers (A04).

**Links.** NFR10 (usability for mixed technical skills); SD12 Accurate stock levels, SD14 New order notification and SD16 Easy listing and updates; PR05 hurts PR11 Low effort (TN2). In FN2, the Producer pool has no user task. "Notify producer" (MP19) sends each producer its order, and "Record failed notification" lets the network admin contact the producer by hand.

**Design.** The group kept the producer out of the checkout. FN1 and FN2 need no action from a producer, and a failed notification has a manual fallback, so no producer loses an order because of a technical failure.

**Critical view.** The checkout still depends on one producer task: accurate stock (SD12). "Check stock" in FN1 trusts the stock levels that producers keep. If a producer cannot update its stock easily, customers meet more unavailable items and more amendments, and CU08 hurts CU13 Convenience. Thus the low effort for producers moves a cost to customers. The manual fallback also moves work to the network admin. Task 2 must give producers a stock update that needs no technical training.

**Sources.** UWE Bristol (2026a), p. 1; BCS Code of Conduct, 1(d) (BCS, The Chartered Institute for IT, 2022); Department for Science, Innovation and Technology (2025).

## LP09 Food waste and surplus pricing (ethical, social)

**Issue.** Surplus discounts reduce food waste, an aim of the case study. They affect the producers (A04), who lose income, and the customers (A01 to A03), who pay less.

**Links.** FR19, R15 and DS4; P10 Offer surplus produce; NW16 helps NW12 Sustainability; PR12 Fair income per sale; SD42. In FN1, the service task "Calculate order total with surplus discounts" (`g5-calculate-order-total`) applies `SURPLUS_DISCOUNT`, a fixed mock rate of 10%. In FN2, the commission comes from the discounted subtotal.

**Design.** In run O1, the surplus sourdough costs £4.05 instead of £4.50. After the FN2 split, Harbourside Bakery receives £3.85 instead of £4.28, so it carries £0.43 of the £0.45 discount. P10 says that the producer sets the discount, so Task 2 must replace the fixed rate with the rate of each surplus offer.

**Critical view.** A discounted sale is better than waste. But the network keeps its 5% on the reduced price, so the producer pays nearly all of the cost of a goal (NW12) that the network shares. A reduced or zero commission on surplus items is fairer. However, it reduces the income of the network (NW10) and makes TN1 stronger, so the network must decide it as a business rule (SD21). Also, the review form shows the reduced price, but it does not tell the customer that the item is a surplus offer.

**Sources.** UWE Bristol (2026a), p. 2; United Nations (no date), target 12.3; BCS Code of Conduct, 1(a) (BCS, The Chartered Institute for IT, 2022).

## LP10 Allergen information for substitutes (legal)

**Issue.** When an item is unavailable, FN1 offers a similar product from a different producer. A substitute can contain different allergens, so a customer (A01 to A03) with an allergy can receive an unsafe product.

**Links.** FR02 (allergen warnings), SD02 Product information and DS1; SD08, CU08 Amend unavailable items, MP07 and B02. In FN1, "Find substitutes from other producers" (`g5-find-substitutes`) supplies the checklist `acceptedSubstitutes` of `form-amend-order`. In the first run O2, the label of each option showed only the product name, the producer and the price, and the customer accepted "Dark rye loaf from Mill Lane Bakery" with no allergen information.

**Design.** The group changed the worker (`0275c8f`). Each product in the mock catalogue lists its allergens, and each substitute carries `allergenInfo`, for example "Allergens: gluten (rye), sesame". A unit test checks this. The FN1 owners then added the table "Similar products from other producers" to `form-amend-order`, with an Allergens column. The screenshot of the O2 rerun shows the allergens in the Form (30 Nov 2026, task1-workers/screenshots/O2-allergens.png), and in run E2 the substitutes carried `allergenInfo`.

**Critical view.** Substitutes keep the sale and reduce failed orders, but they add a safety risk that the original product did not have. The 30-minute amendment limit adds time pressure. A table on the Form is a sufficient fix for Task 1. Task 2 must store the allergens as structured product data (DS1), so that the platform offers only substitutes with no allergen that the original product did not contain. The legal duty applies to every item before the purchase is concluded, not only to substitutes.

**Sources.** UWE Bristol (2026a), p. 2; *Regulation (EU) No 1169/2011*, Arts 9(1)(c), 14(1) and 14(2); *Food Information Regulations 2014* (SI 2014/1855).

## LP11 Professional practice on a shared cluster (professional)

**Issue.** All groups of the module share one Camunda cluster. Job types and message names are global on the cluster, so the work of one group can change the results of another group.

**Links.** NFR11 Deployability, NFR12 Maintainability (naming rules) and NFR13 Replaceable external interfaces. `test-runs.md` records that in the first attempts of O7 and O8, a worker that is not ours completed our `check-stock` jobs. It set the variables `stockOk` and `shortItems`, which our code does not use. `PREFIX` in `handlers.py`; `.env.example` and `.gitignore`.

**Design.** The group recorded the two attempts as not valid and repeated the runs. It then gave all job types the prefix `g5-`: FN2 in `2033ddc`, and FN1 in `ab3cc1d` with the Hub snapshot 6.1b-shamy-6. The FN1 to FN2 hand-over message also has the prefix (`g5-order-awaiting-payment`, `8666b88`). It uses `orderId` as the correlation key, so while a payment for an order is active, a second message for it starts no new instance. The API client secret stays in `.env`, which Git ignores.

**Critical view.** The prefix is a naming convention, not a security control. It prevents accidents, not a deliberate action by another client. Since 30 Nov 2026, the FN1 job types, where the fault occurred, also have the prefix, and run H5 ran FN1 to FN2 with them. The messages `payment-confirmed` and `payment-declined` also have plain names. Their correlation keys are random order IDs, so the risk is low but not zero. Our workers could also complete the jobs of another group, which BCS 2(f) asks members to avoid. For Task 2, a separate engine, or a namespace in all names from the start, removes this type of fault.

**Sources.** BCS Code of Conduct, 1(a), 2(f) and 3(a) (BCS, The Chartered Institute for IT, 2022).

## References

BCS, The Chartered Institute for IT (2022) *BCS Code of Conduct*. Available at: https://www.bcs.org/media/2211/bcs-code-of-conduct.pdf (Accessed: 23 November 2026).

*Consumer Contracts (Information, Cancellation and Additional Charges) Regulations 2013* (SI 2013/3134). Available at: https://www.legislation.gov.uk/uksi/2013/3134/contents (Accessed: 24 November 2026).

*Data (Use and Access) Act 2025*, c. 18. Available at: https://www.legislation.gov.uk/ukpga/2025/18/contents (Accessed: 24 November 2026).

*Data (Use and Access) Act 2025 (Commencement No. 6 and Transitional and Saving Provisions) Regulations 2026* (SI 2026/82). Available at: https://www.legislation.gov.uk/uksi/2026/82 (Accessed: 23 November 2026).

Department for Science, Innovation and Technology (2025) *Digital Inclusion Action Plan: First Steps* (CP 1267). Available at: https://www.gov.uk/government/publications/digital-inclusion-action-plan-first-steps (Accessed: 29 November 2026).

*Equality Act 2010*, c. 15. Available at: https://www.legislation.gov.uk/ukpga/2010/15/contents (Accessed: 25 November 2026).

*Food Information Regulations 2014* (SI 2014/1855). Available at: https://www.legislation.gov.uk/uksi/2014/1855/contents (Accessed: 29 November 2026).

GOV.UK (no date a) *Business records if you're self-employed: how long to keep your records*. Available at: https://www.gov.uk/self-employed-records/how-long-to-keep-your-records (Accessed: 28 November 2026).

GOV.UK (no date b) *Running a limited company: company and accounting records*. Available at: https://www.gov.uk/running-a-limited-company/company-and-accounting-records (Accessed: 25 November 2026).

HM Revenue & Customs (no date) *Selling goods or services on a digital platform*. Available at: https://www.gov.uk/guidance/selling-goods-or-services-on-a-digital-platform (Accessed: 24 November 2026).

PCI Security Standards Council (2025) *How does an e-commerce merchant meet the SAQ A eligibility criteria for scripts? (FAQ 1588)*. Available at: https://www.pcisecuritystandards.org/faqs/1588/ (Accessed: 25 November 2026).

*Platform Operators (Due Diligence and Reporting Requirements) Regulations 2023* (SI 2023/817). Available at: https://www.legislation.gov.uk/uksi/2023/817/contents (Accessed: 26 November 2026).

*Regulation (EU) 2016/679 (United Kingdom General Data Protection Regulation)*. Available at: https://www.legislation.gov.uk/eur/2016/679/contents (Accessed: 26 November 2026).

*Regulation (EU) 2019/1150 of the European Parliament and of the Council of 20 June 2019 on promoting fairness and transparency for business users of online intermediation services*. Available at: https://www.legislation.gov.uk/eur/2019/1150/contents (Accessed: 29 November 2026).

*Regulation (EU) No 1169/2011 of the European Parliament and of the Council of 25 October 2011 on the provision of food information to consumers*. Available at: https://www.legislation.gov.uk/eur/2011/1169/contents (Accessed: 29 November 2026).

Stripe (no date) *Testing*. Available at: https://docs.stripe.com/testing (Accessed: 28 November 2026).

United Nations (no date) *Goal 12: Ensure sustainable consumption and production patterns*. Available at: https://sdgs.un.org/goals/goal12 (Accessed: 29 November 2026).

UWE Bristol (2026a) *Bristol Regional Food Network: digital marketplace* [Case study]. UFCFTR-30-3 Distributed and Enterprise Software Development. Unpublished. Copy in [case_study/Case Study - v2.pdf](../../case_study/Case%20Study%20-%20v2.pdf).

W3C (2024) *Web Content Accessibility Guidelines (WCAG) 2.2*. W3C Recommendation, 12 December 2024. Available at: https://www.w3.org/TR/WCAG22/ (Accessed: 27 November 2026).

## Checks (12.3)

Royden checked LP01 to LP06 against `main` on 7 December 2026, after #186, #188, #190 and #192 were merged. Hasaan checks LP07 to LP11.

| Check | Result |
|---|---|
| Each model element named in LP01 to LP06 exists with that name: "Give payment details", "Choose to retry or cancel", "Refund payment", "Tell the customer", "Order confirmed", "Reservation expired", "Record payment for settlement", "Stock hold expired", "Record the payout attempt" and "Record the settlement run" | Match |
| The code named in LP01 to LP06 exists in `task1-workers/`: the job types `g5-notify-customer`, `g5-submit-payment`, `g5-record-payment` and `g5-refund-payment`, the list `payment_attempts`, `PREFIX`, and `HOLD_MINUTES`, `REMINDER_MINUTES_BEFORE` and `CUSTOMER_ID` in `.env.example` | Match |
| No Form and no FN2 variable holds card data, a name or an address | Match |
| The payment service is a mock: `payment-details` offers four sandbox options, and `mock_services.py` answers as the sandbox would | Match |
| The audit records exist: `g5-record-payment` stores `paymentReference` and `paymentSplit`, and `payment_attempts` records each attempt | Match. The list is kept only in memory, which is the gap LP04 describes |
| The runs cited in LP03, LP05 and LP06 are in `test-runs.md` | Match |
| The worker runs have an Operate screenshot, as `test-runs.md` and #175 require | Still open (LP06) |
| The FN2 Test mode cases P1 and P2 describe how they ran | Fixed: they said "until the 6.3 workers exist" |
| The sources of LP01 to LP06 are in the reference list, in Cite Them Right Harvard form, with an access date | Match |
| Points created by the final models and code | None new. The P07 workers of #192 also keep their records in memory, which LP04 already covers |