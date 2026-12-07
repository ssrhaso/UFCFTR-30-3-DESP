"""Start a test instance of process_order, process_payment or settle_producer_payments.

    python start.py order                  main path, three items, all in stock
    python start.py order --unavailable    adds the Rye loaf, which has no stock (amend path)
    python start.py order --no-postcode    no postcode, so no food miles
    python start.py payment                FN2 with the example order of process-payment.md
    python start.py handover               FN2 through its message start, as the FN1 end event does (S2)
    python start.py settlement             P07 at "Settlement run requested", with no variables
"""

import argparse
import asyncio
import json
import os

from pyzeebe import ZeebeClient

import handlers
import mock_services as mock
from connection import create_channel

PAYMENT_HOLD_MINUTES = 30


def customer_id() -> str:
    customer = os.getenv("CUSTOMER_ID")
    if not customer:
        raise SystemExit("Set CUSTOMER_ID in .env to the Tasklist user who plays the customer. "
                         "The user tasks of process_order and process_payment are assigned to this user.")
    return customer


def order_variables(args) -> dict:
    basket = [{"productId": "P-101", "quantity": 2}, {"productId": "P-102", "quantity": 1},
              {"productId": "P-201", "quantity": 1}]
    if args.unavailable:
        basket.append({"productId": "P-202", "quantity": 1})
    variables = {"customerId": customer_id(), "basket": basket}
    if not args.no_postcode:
        variables["postcode"] = "BS16 1QY"
    return variables


def payment_variables() -> dict:
    customer = customer_id()
    order_id = mock.new_id("ORD")
    return {
        "orderId": order_id,
        "customerId": customer,
        "orderTotal": 48.60,
        "producerOrders": [
            {"producerOrderId": f"{order_id}-P1", "producerId": "PR-01", "subtotal": 30.00},
            {"producerOrderId": f"{order_id}-P2", "producerId": "PR-02", "subtotal": 18.60},
        ],
        # must be in the future, or the expiry event sub-process stops the payment at once
        "reservationId": mock.new_id("RES"),
        "reservationExpiresAt": mock.iso(mock.now() + mock.timedelta(minutes=PAYMENT_HOLD_MINUTES)),
    }


async def main(args) -> None:
    client = ZeebeClient(create_channel())
    if args.process == "handover":
        variables = payment_variables()
        await client.publish_message(handlers.HANDOVER_MESSAGE, correlation_key=variables["orderId"],
                                     variables=variables)
        print(f"Published {handlers.HANDOVER_MESSAGE} for {variables['orderId']}. The message start of process_payment starts it")
    else:
        if args.process == "order":
            process_id, variables = "process_order", order_variables(args)
        elif args.process == "settlement":
            # the run needs no start variables: g5-collect-settlement-data reads the week from DS3
            process_id, variables = "settle_producer_payments", {}
        else:
            process_id, variables = "process_payment", payment_variables()
        response = await client.run_process(process_id, variables=variables)
        print(f"Started {process_id}, process instance key {response.process_instance_key}")
    print(json.dumps(variables, indent=2))
    print("Follow it in Operate. Complete the user tasks in Tasklist.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("process", choices=["order", "payment", "handover", "settlement"])
    parser.add_argument("--unavailable", action="store_true", help="order: add an item with no stock")
    parser.add_argument("--no-postcode", action="store_true", help="order: leave out the postcode")
    asyncio.run(main(parser.parse_args()))
