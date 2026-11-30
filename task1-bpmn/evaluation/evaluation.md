# Critical evaluation of the legal, ethical, social and professional points

**Authors:** Royden Dias (LP01 to LP06), Hasaan Ahmad (LP07 to LP11)

**Status:** Draft. The entries for LP01 to LP06 follow.

This file evaluates each point of [lesp-points.md](lesp-points.md) (issue #182). Each entry gives the issue, its links to the requirements, the models and the code, the effect on the design, a critical view and the sources.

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

**Links.** FR19, R15 and DS4; P10 Offer surplus produce; NW16 helps NW12 Sustainability; PR12 Fair income per sale; SD42. In FN1, the service task "Calculate order total with surplus discounts" (`calculate-order-total`) applies `SURPLUS_DISCOUNT`, a fixed mock rate of 10%. In FN2, the commission comes from the discounted subtotal.

**Design.** In run O1, the surplus sourdough costs £4.05 instead of £4.50. After the FN2 split, Harbourside Bakery receives £3.85 instead of £4.28, so it carries £0.43 of the £0.45 discount. P10 says that the producer sets the discount, so Task 2 must replace the fixed rate with the rate of each surplus offer. Also, `functionalities.md` lists the surplus discounts as out of scope for FN1, but FN1 applies them (11.2).

**Critical view.** A discounted sale is better than waste. But the network keeps its 5% on the reduced price, so the producer pays nearly all of the cost of a goal (NW12) that the network shares. A reduced or zero commission on surplus items is fairer. However, it reduces the income of the network (NW10) and makes TN1 stronger, so the network must decide it as a business rule (SD21). Also, the review form shows the reduced price, but it does not tell the customer that the item is a surplus offer.

**Sources.** UWE Bristol (2026a), p. 2; United Nations (no date), target 12.3; BCS Code of Conduct, 1(a) (BCS, The Chartered Institute for IT, 2022).

## LP10 Allergen information for substitutes (legal)

**Issue.** When an item is unavailable, FN1 offers a similar product from a different producer. A substitute can contain different allergens, so a customer (A01 to A03) with an allergy can receive an unsafe product.

**Links.** FR02 (allergen warnings), SD02 Product information and DS1; SD08, CU08 Amend unavailable items, MP07 and B02. In FN1, "Find substitutes from other producers" (`find-substitutes`) supplies the checklist `acceptedSubstitutes` of `form-amend-order`. In the first run O2, the label of each option showed only the product name, the producer and the price, and the customer accepted "Dark rye loaf from Mill Lane Bakery" with no allergen information.

**Design.** The group changed the worker (`0275c8f`). Each product in the mock catalogue lists its allergens, and each substitute carries `allergenInfo`, for example "Allergens: gluten (rye), sesame". A unit test checks this. The FN1 owners then added the table "Similar products from other producers" to `form-amend-order`, with an Allergens column, and the O2 rerun shows the allergens (30 Nov 2026).

**Critical view.** Substitutes keep the sale and reduce failed orders, but they add a safety risk that the original product did not have. The 30-minute amendment limit adds time pressure. A table on the Form is a sufficient fix for Task 1. Task 2 must store the allergens as structured product data (DS1), so that the platform offers only substitutes with no allergen that the original product did not contain. The legal duty applies to every item before the purchase is concluded, not only to substitutes.

**Sources.** UWE Bristol (2026a), p. 2; *Regulation (EU) No 1169/2011*, Arts 9(1)(c), 14(1) and 14(2); *Food Information Regulations 2014* (SI 2014/1855).

## LP11 Professional practice on a shared cluster (professional)

**Issue.** All groups of the module share one Camunda cluster. Job types and message names are global on the cluster, so the work of one group can change the results of another group.

**Links.** NFR11 Deployability, NFR12 Maintainability (naming rules) and NFR13 Replaceable external interfaces. `test-runs.md` records that in the first attempts of O7 and O8, a worker that is not ours completed our `check-stock` jobs. It set the variables `stockOk` and `shortItems`, which our code does not use. `FN2_PREFIX` in `handlers.py`; `.env.example` and `.gitignore`.

**Design.** The group recorded the two attempts as not valid and repeated the runs. It then gave all job types the prefix `g5-`: FN2 in `2033ddc`, and FN1 in `ab3cc1d` with the Hub snapshot 6.1b-shamy-6. The FN1 to FN2 hand-over message also has the prefix (`g5-order-awaiting-payment`, `8666b88`). It uses `orderId` as the correlation key, so while a payment for an order is active, a second message for it starts no new instance. The API client secret stays in `.env`, which Git ignores.

**Critical view.** The prefix is a naming convention, not a security control. It prevents accidents, not a deliberate action by another client. Since 30 Nov 2026, the FN1 job types, where the fault occurred, also have the prefix, and run H5 ran FN1 to FN2 with them. The messages `payment-confirmed` and `payment-declined` also have plain names. Their correlation keys are random order IDs, so the risk is low but not zero. Our workers could also complete the jobs of another group, which BCS 2(f) asks members to avoid. For Task 2, a separate engine, or a namespace in all names from the start, removes this type of fault.

**Sources.** BCS Code of Conduct, 1(a), 2(f) and 3(a) (BCS, The Chartered Institute for IT, 2022).

## References

BCS, The Chartered Institute for IT (2022) *BCS Code of Conduct*. Available at: https://www.bcs.org/media/2211/bcs-code-of-conduct.pdf (Accessed: 23 November 2026).

Department for Science, Innovation and Technology (2025) *Digital Inclusion Action Plan: First Steps* (CP 1267). Available at: https://www.gov.uk/government/publications/digital-inclusion-action-plan-first-steps (Accessed: 29 November 2026).

*Food Information Regulations 2014* (SI 2014/1855). Available at: https://www.legislation.gov.uk/uksi/2014/1855/contents (Accessed: 29 November 2026).

*Regulation (EU) 2019/1150 of the European Parliament and of the Council of 20 June 2019 on promoting fairness and transparency for business users of online intermediation services*. Available at: https://www.legislation.gov.uk/eur/2019/1150/contents (Accessed: 29 November 2026).

*Regulation (EU) No 1169/2011 of the European Parliament and of the Council of 25 October 2011 on the provision of food information to consumers*. Available at: https://www.legislation.gov.uk/eur/2011/1169/contents (Accessed: 29 November 2026).

United Nations (no date) *Goal 12: Ensure sustainable consumption and production patterns*. Available at: https://sdgs.un.org/goals/goal12 (Accessed: 29 November 2026).

UWE Bristol (2026a) *Bristol Regional Food Network: digital marketplace* [Case study]. UFCFTR-30-3 Distributed and Enterprise Software Development. Unpublished. Copy in [case_study/Case Study - v2.pdf](../../case_study/Case%20Study%20-%20v2.pdf).
