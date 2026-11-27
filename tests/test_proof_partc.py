from eval.make_proof import hand_check


HAND_CHECK = """\
## A. Kept questions
| # | Note | Question | Answer | Right? | Useful? | Comment |
|---|---|---|---|---|---|---|
| 1 | note | Kept question? | answer | y | y | |

## B. Removed questions
| # | Note | Question | Answer | Reason | Y/N | Comment |
|---|---|---|---|---|---|---|
| 3 | note | First removal? | answer | reason | n | |
"""

PART_C = """\
## C. Removed questions
| # | Note | Question | Answer | Reason | Y/N | Comment |
|---|---|---|---|---|---|---|
| C1 | note |   Second Removal?   | answer | reason | Y | |
| C2 | note | Third Removal? | answer | reason | n | |
| C3 | note | Blank mark? | answer | reason | | |
| C4 | note | Unclear mark? | answer | reason | unsure | |
"""


def test_hand_check_includes_part_c(tmp_path):
    path = tmp_path / "HAND-CHECK.md"
    part_c_path = tmp_path / "HAND-CHECK-PART-C-2026-11-25.md"
    path.write_text(HAND_CHECK)
    part_c_path.write_text(PART_C)

    assert hand_check(path, part_c_path) == {
        "verdicts": {"first removal?": "n", "second removal?": "y", "third removal?": "n"},
        "kept_marked": 1,
        "kept_right": 1,
        "removed_marked": 3,
        "removed_right": 1,
        "removed_marked_c": 2,
        "removed_right_c": 1,
    }


def test_hand_check_without_part_c(tmp_path):
    path = tmp_path / "HAND-CHECK.md"
    path.write_text(HAND_CHECK)

    assert hand_check(path, tmp_path / "HAND-CHECK-PART-C-2026-11-25.md") == {
        "verdicts": {"first removal?": "n"},
        "kept_marked": 1,
        "kept_right": 1,
        "removed_marked": 1,
        "removed_right": 0,
        "removed_marked_c": 0,
        "removed_right_c": 0,
    }
