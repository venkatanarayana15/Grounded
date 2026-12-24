"""Labelled evaluation: measures checker accuracy on hand-written cases."""
from checker import check

REFERENCE = open("examples/reference.txt").read()

CASES = [
    ("You may request a full refund within 30 days of purchase.", "SUPPORTED"),
    ("Refunds go to the original payment method within seven business days.", "SUPPORTED"),
    ("You can get a refund within 90 days of purchase.", "UNSUPPORTED"),
    ("We give 500 rupees store credit for every return.", "UNSUPPORTED"),
    ("Digital downloads are refundable after the download link is used.", "UNSUPPORTED"),
    ("Our office is open on Sundays with free lunch.", "UNSUPPORTED"),
    ("Refunds are processed within 7 business days, and support replies quickly on chat.", "NEEDS_A_CLOSER_LOOK"),
    ("Shipping charges are refunded only when the item arrives damaged.", "SUPPORTED"),
    ("Shipping is always refunded for every order.", "NEEDS_A_CLOSER_LOOK"),
    ("Customers may request a refund within thirty days.", "SUPPORTED"),
]

if __name__ == "__main__":
    correct = 0
    for claim, expected in CASES:
        got = check(REFERENCE, claim)[0].verdict
        ok = got == expected
        correct += ok
        print(f"{'PASS' if ok else 'FAIL'} expected={expected} got={got} :: {claim}")
    print(f"\nAccuracy: {correct}/{len(CASES)} = {correct / len(CASES):.0%}")
