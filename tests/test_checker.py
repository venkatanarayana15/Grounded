import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from checker import check

REFERENCE = open(os.path.join(os.path.dirname(__file__), "..", "examples", "reference.txt")).read()


def verdicts(answer_file):
    path = os.path.join(os.path.dirname(__file__), "..", "examples", answer_file)
    return [v.verdict for v in check(REFERENCE, open(path).read())]


def test_supported_example():
    assert verdicts("answer_supported.txt") == ["SUPPORTED", "SUPPORTED"]


def test_unsupported_example():
    result = verdicts("answer_unsupported.txt")
    assert "UNSUPPORTED" in result


def test_in_between_example():
    result = verdicts("answer_partial.txt")
    assert result[0] in ("NEEDS_A_CLOSER_LOOK", "SUPPORTED")
    assert result[0] != "UNSUPPORTED"


if __name__ == "__main__":
    test_supported_example()
    test_unsupported_example()
    test_in_between_example()
    print("All tests passed.")
