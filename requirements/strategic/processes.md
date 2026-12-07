# 1.2 Major processes, functions and responsibilities

**Authors:** Shamy, Ishaq Modassir Mushtaq
**Task:** [#80](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/80), Figure 1: strategic BPMN model
**Status:** Task 1 submission version

## 1. Purpose and scope

This document lists the major business processes of the Bristol Regional Food Network marketplace, the function that owns each process (or the pool, for the one process outside the network), and the responsibilities of each actor in it. The strategic BPMN model (Figure 1) shows each process as one activity. The functions become the lanes of the network pool.

The actors and the external services are in [actors.md](actors.md) ([#79](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/79)). This document uses its IDs: A01 to A07 for the actors and E01 to E06 for the external organisations and services. The chosen use case is Use Case 2: Customer Multi-Vendor Order, Checkout and Payment ([use-case.md](../scope/use-case.md)). The "In UC2" column shows the processes that it needs.

The scope is the whole marketplace, because the strategic model shows the full enterprise. The level is strategic: each process is a unit of work that one function owns, with a trigger and an outcome. The steps inside a process belong to the operational models (Figure 2).

Source keys: CS is the case study (UWE Bristol, 2026a), with the page number. UC1, UC2 and UC3 are the three use cases (UWE Bristol, 2026b). The repository holds UC2 in full. The rows from UC1 and UC3 use the summary of each in actors.md.

## 2. Functions

A function is an area of the enterprise with its own responsibility. The functions of the BRF Network (A05, the Bristol Regional Food Network) are the lanes of its pool in Figure 1. The customer and the producer are separate pools, so their work is not a lane of the network.

| ID | Function | Pool | Purpose | Used by | Takes part in |
|---|---|---|---|---|---|
| F01 | Catalogue management | BRF Network (A05) | Keeps the product listings, the stock and the categories that the customers browse, and shows the content of the other lanes next to the products | P01, P03 | P05, P09, P11 |
| F02 | Order management | BRF Network (A05) | Turns a basket into a confirmed marketplace order, splits it by producer, keeps each producer informed of its orders, and handles delivery problems and refund requests after the order | P04, P12 | P05, P06, P10 |
| F03 | Finance and settlements | BRF Network (A05) | Takes the customer payments, calculates the 5% commission and settles the producers each week with an audit trail | P05, P07 | None |
| F04 | Quality and traceability | BRF Network (A05) | Keeps the certification, allergen and best-before information, the records that link customers, products and producers, and the incident process | P02, P08 | P01 |
| F05 | Community and sustainability | BRF Network (A05) | Reports food miles and runs the community features of the case study: surplus produce offers and the educational content that connects customers to the farms. Named for the sustainability (food miles, surplus produce) and community (education) features of the case study (CS p. 2) | P09, P10, P11 | None |

Renamed on 6 Nov 2026 so that the lanes read as organisational functions: F01 was "Product listing", F02 "Orders", F03 "Finance" and F05 "Quality assurance and community features". The IDs F01 to F05 are unchanged.

**Notes:**

- The customer and the producer pools have no functions in this list. Their work appears as the owner of P06 (the producer) and in the responsibilities of section 4. The network owns the listing (P01) and the browsing (P03), because the marketplace runs them; the producer and the customer supply the input.
- The two UC3 roles in actors.md (A06, marketplace administrator, and A07, authorised marketplace representative) sit in F04. The incident process is the only one that needs them.
- The notification service (E03) and the postcode distance service (E04) are not functions. The processes that use them are P04, P05, P08, P09 and P10. Their place in the model is open (Q3 in actors.md).

## 3. Major processes

Each process has a verb-noun name. The owning function is the lane that holds the activity in Figure 1. P06 has no function, because the Producer lane owns it. The second column of participants lists the functions, pools and external services that take part without owning the process.

| ID | Process | Owning function | Also involved | Trigger | Outcome | Source | In UC2 |
|---|---|---|---|---|---|---|---|
| P01 | Manage products | F01 Catalogue management | Producer (A04), F04 Quality | A producer has a new product, or its availability, stock or price changes | The listing shows the name, the description, the price, the availability timeframe, the stock, the category, the harvest date, the farm origin, and the organic, allergen and best-before information | CS pp. 1-2, UC1 | No (its stock data is an input) |
| P02 | Verify organic certification | F04 Quality and traceability | E02 Certification service | A producer marks a product as organic | The product shows a verified organic status, or the claim is rejected | CS p. 2, UC1 | No |
| P03 | Browse and search catalogue | F01 Catalogue management | Customer (A01 to A03) | A customer opens the marketplace | The customer finds products by category or by search, sees the harvest dates, the farm origin and the seasonal availability, and adds products to a basket | CS p. 2, UC2 | Yes (the start of UC2) |
| P04 | Process order | F02 Order management | Customer (A01 to A03), Producer (A04) | A customer proceeds to checkout | The stock is checked, the producers and the delivery or collection arrangements are identified, the customer confirms, and the marketplace order is split into producer order elements | CS p. 2, UC2 | Yes |
| P05 | Process payment | F03 Finance and settlements | Customer (A01 to A03), F01 Catalogue management, F02 Order management, E01 Payment service, E03 Notification service | A confirmed order needs payment | The payment succeeds and the order is confirmed, the stock is updated and the producers are notified, or the customer retries after a decline, or the process follows the exception path when the payment service is unavailable. The amount of each producer and the 5% commission are calculated | CS p. 2, UC2 | Yes |
| P06 | Fulfil order | Producer lane (A04) | F02 Order management, Customer (A01 to A03) | A producer receives a confirmed producer order element | The producer prepares the goods for the agreed delivery or collection, and delivers them or hands them over. The producer sees each order at least 48 hours before the goods must be ready (the lead time for preparation) | CS pp. 1-2 | No (follows UC2) |
| P07 | Settle producer payments | F03 Finance and settlements | Producer (A04), E06 Tax authority | The weekly settlement date | Each producer receives the amount for its orders less the 5% commission, with an audit trail that is suitable for tax reporting | CS p. 2 | No (follows UC2) |
| P08 | Handle quality incident | F04 Quality and traceability | Customer (A01 to A03), Producer (A04), E03 Notification service | A customer, a producer or the administrator reports a food quality or safety concern | The records that link the customer, the product and the producer identify everyone affected, they are contacted, and the representative reviews the incident and closes it or requests further action | CS p. 2, UC3 | No |
| P09 | Report food miles | F05 Community and sustainability | F01 Catalogue management, E04 Postcode distance service | A product is shown, or an order is placed, with a customer postcode | The customer sees the distance between the farm and the delivery or collection point, from the postcodes | CS p. 2 | No |
| P10 | Offer surplus produce | F05 Community and sustainability | F02 Order management, Producer (A04), E03 Notification service | A producer has surplus produce | A last-minute discount is published and the interested customers are told | CS p. 2 | No |
| P11 | Share educational content | F05 Community and sustainability | F01 Catalogue management, Producer (A04) | A producer writes a seasonal recipe, storage guidance or a farm story | The content is published next to the products of the producer | CS p. 2 | No |
| P12 | Handle order issue | F02 Order management | Customer (A01 to A03), Producer (A04), F03 Finance and settlements, E01 Payment service, E03 Notification service | A customer reports a late or missing delivery, wrong or damaged goods, or asks for a refund after the order is confirmed | The case is resolved: a redelivery or collection is arranged with the producer, or F03 refunds the customer through E01, and the customer is told | Group design decision D8 (interactions.md, section 8); the sources are silent | No (follows UC2) |

**Notes:**

- P04 and P05 are the two halves of Use Case 2. The use case runs from the checkout (P04) to the payment result, the stock update and the producer notifications (P05). Together they are the likely call activity for the first operational model ([#49](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/49)). The candidate functionalities are identified in [#86](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/86) and agreed with the tutor in [#88](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/88).
- P03 is the first sentence of UC2 ("a customer browses or searches the marketplace and adds products ... to their basket"). It is a separate process here because browsing happens many times before one checkout.
- P01 is the listing half of Use Case 1. It is split from P02 because the certification check needs an external service and has its own exception path (service unavailable).
- The sources do not describe how a producer joins the network. There is no onboarding process in this list (G1 below).

## 4. Responsibilities

One row for each process. Each cell gives the part of the actor in the process, or "none".

| ID | Process | Customer (A01 to A03) | Producer (A04) | BRF Network (A05), by function | External (E01 to E06) |
|---|---|---|---|---|---|
| P01 | Manage products | None | Lists the product with its name, description, price and availability timeframe. Updates the stock and the seasonal availability. States the organic status, the allergens and the best-before date | F01 stores and publishes the listing. F04 keeps the traceability fields | None |
| P02 | Verify organic certification | None | Claims the certification and gives its details | F04 sends the claim for verification and records the result | E02 checks the certification |
| P03 | Browse and search catalogue | Browses by category, searches, reads the harvest date, the farm origin and the seasonal availability, and fills the basket | None | F01 serves the catalogue and the search | None |
| P04 | Process order | Proceeds to checkout, amends the order when an item is unavailable, reviews the order and confirms | Keeps the stock accurate (through P01) so that the check is right. Has set its delivery or collection arrangements | F02 checks the stock, identifies the producers and the arrangements, creates the marketplace order and splits it by producer | None |
| P05 | Process payment | Submits the payment and retries after a decline | Receives the notification of a new order | F03 submits the payment, handles the decline and the unavailable paths, confirms the order, calculates the producer amounts and the commission, and triggers the stock update and the producer notifications when the payment succeeds. F01 updates the stock. F02 notifies the producers | E01 takes the payment and returns success, decline or unavailable. E03 sends the notifications |
| P06 | Fulfil order | Receives the delivery or collects the goods | Prepares the goods for the agreed delivery or collection, and delivers them or hands them over | F02 shows the producer its incoming orders at least 48 hours ahead | None |
| P07 | Settle producer payments | None | Receives the settlement and uses the audit trail for its accounts and tax | F03 calculates the amount of each producer less the 5% commission, pays it weekly and keeps the audit trail | E06 receives the tax reports of the producers. The payer of the settlements is open (Q2 in actors.md) |
| P08 | Handle quality incident | Reports a concern. Receives the food safety notice | Reports a concern. Answers the questions of the network and withdraws the product if asked | F04: A06 reports or receives the concern and finds the affected customers, products and producers from the records. A07 reviews the incident and closes it or requests further action | E03 sends the notices. E05 sets the data protection rules for the records |
| P09 | Report food miles | Gives a postcode and reads the food miles | Gives the postcode of the farm (through P01) | F05 calculates the distance and F01 shows it | E04 gives the distance between the postcodes |
| P10 | Offer surplus produce | Receives the offer and orders through P04 | Reports the surplus and sets the discount | F05 publishes the offer. F02 applies the discount to the order | E03 tells the customers |
| P11 | Share educational content | Reads the content | Writes the recipes, the storage guidance and the farm stories | F05 collects the content and F01 publishes it with the products | None |
| P12 | Handle order issue | Reports the problem or asks for the refund. Receives the resolution | Answers the enquiry and redelivers, or accepts the return, if asked | F02 owns the case, checks the order records and decides. F03 executes the refund | E01 processes the refund. E03 carries the notices to the producer |

**Decisions:**

- **Stock update after payment:** P05 triggers it and F01 (Catalogue management) performs it, because F01 keeps the stock and the availability check in P04 reads the same data. In Figure 1 the activity is in the F01 lane, with a sequence flow from the payment success in P05.
- **Producer notification:** P05 triggers it and F02 (Order management) sends it, because F02 owns the producer order elements. In Figure 1 the activity is in the F02 lane, with a sequence flow from the payment success in P05.

## 5. Mapping to the requirements of the case study

Each requirement of the Stakeholder Requirements and the System Requirements sections of the case study maps to at least one process. The first column is the section of the case study.

| Section | Requirement | Processes |
|---|---|---|
| Producers (CS p. 1) | List products with names, descriptions, pricing and availability timeframes | P01 |
| Producers (CS p. 1) | Frequent seasonal inventory updates without technical knowledge | P01 |
| Producers (CS p. 1) | Visibility of incoming orders with at least 48 hours of lead time | P05, P06 |
| Producers (CS p. 2) | Weekly payment settlements with transparent audit trails for tax reporting and accounting | P07 |
| Customers (CS p. 2) | Browsing by category: vegetables, dairy, bakery, preserves and seasonal specialities | P03 |
| Customers (CS p. 2) | Search for specific items | P03 |
| Customers (CS p. 2) | Harvest dates, farm origin and seasonal availability indicators | P01, P03 |
| Customers (CS p. 2) | Checkout for single-vendor and multi-vendor orders, with clear supplier responsibilities, delivery arrangements and collection procedures | P04, P06 |
| Core functionality (CS p. 2) | Product management with seasonal availability updates and inventory management | P01 |
| Core functionality (CS p. 2) | Aggregation of multi-vendor orders with transparency about supplier responsibilities and delivery commitments | P04 |
| Core functionality (CS p. 2) | Secure payment for single and multiple vendor orders | P05 |
| Core functionality (CS p. 2) | Distribution of payments to the producers according to agreed timeframes | P07 |
| Core functionality (CS p. 2) | Automatic calculation of the 5% commission | P05, P07 |
| Core functionality (CS p. 2) | Compliance with data protection and financial services regulations | P05, P07, P08 (a constraint on each, not a process of its own) |
| Quality assurance (CS p. 2) | Organic certification status, allergen warnings and best-before dates | P01, P02 |
| Quality assurance (CS p. 2) | Records that link customers, products and producers, for rapid communication on quality or food safety concerns | P04 (creates the records), P08 (uses them) |
| Environmental reporting (CS p. 2) | Food miles from postcode-based distances | P09 |
| Community features (CS p. 2) | Surplus produce communication with last-minute discounts | P10 |
| Educational components (CS p. 2) | Seasonal recipes, storage guidance and farm stories | P11 |

Use Case 2 adds these points, which the mapping also covers: the stock check at checkout and the request to amend the order (P04), the split of the marketplace order into producer order elements (P04), the stock update and the producer notifications after payment (P05), the retry after a decline and the exception path when the payment service is unavailable (P05), and the amount of each producer and the commission for a multi-vendor order (P05).

## 6. Open questions

The group settles the first question itself. The tutor answers the other three, and the group asks them at a stand-up.

### Questions for the group

| No. | Question | Reason |
|---|---|---|
| G1 | Does the model need a producer onboarding process? The case study says that forty SMEs are in the network, but it does not say how a producer joins or how its account is set up | It decides if the list has a thirteenth process and if the strategic model has an activity for it |
| G2 | Does the model need a post-sale process for delivery problems and refunds? The sources are silent | Settled on 7 Nov 2026: P12 Handle order issue is added under F02 (D8 in interactions.md). The group tells the tutor at the next stand-up |

### Questions for the tutor

| No. | Question | Reason |
|---|---|---|
| T1 | Which processes become the two functionalities? UC2 (P04 and P05) is the first. The board treats it as given ([#49](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/49)), and [#36](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/36) chooses the other process, for example P01 (manage products), P07 (settle producer payments) or P10 (offer surplus produce). The group proposes its choice and the tutor agrees it | It decides which processes are call activities in [#84](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/84), the table in [#36](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/36) and the second set of operational tasks |
| T2 | Must the second functionality come from inside UC2, or can it be another process of the marketplace? The wording of [#36](https://github.com/ssrhaso/UFCFTR-30-3-DESP/issues/36) suggests another process, but the brief does not say | It decides if the choice in T1 is open to every process in section 3 or only to P04 and P05 |
| T3 | Is P02 (verify organic certification through an external service) required? The case study only says that producers indicate the certification status. The verification service comes from the UC1 summary in actors.md | It decides if P02 and E02 stay in the model |

The three open questions of actors.md (the delivery assumption, the payer of the settlements, and the place of E03 and E04) also apply to P06, P07, P05 and P09.

## 7. References

UWE Bristol (2026a) *Bristol Regional Food Network: digital marketplace* [Case study]. UFCFTR-30-3 Distributed and Enterprise Software Development. Unpublished. Copy in [case_study/Case Study - v2.pdf](../../case_study/Case%20Study%20-%20v2.pdf).

UWE Bristol (2026b) *Assessment Task 1 use cases* [Assessment material]. UFCFTR-30-3 Distributed and Enterprise Software Development. Unpublished. Use Case 2 is in [case_study/Case_study.txt](../../case_study/Case_study.txt).

UWE Bristol (2026c) *Assessment Task 1 brief* [Assessment brief]. UFCFTR-30-3 Distributed and Enterprise Software Development. Unpublished.
