"""Question bank and paired benchmark forms for the opt-in curriculum catalog."""

import json
from collections import Counter, defaultdict
from pathlib import Path

from scripts.demo_dataset import questions as demo_questions


DATA = Path(__file__).resolve().parents[1] / "data" / "questions"
TOPICS = (
    "Arrays", "Linear Search", "Binary Search", "Sorting Algorithms",
    "Fractions and Decimals", "Percentages", "Ratios", "Profit and Loss",
)
PREREQUISITES = {
    "Linear Search": "Arrays",
    "Binary Search": "Arrays",
    "Sorting Algorithms": "Arrays",
    "Percentages": "Fractions and Decimals",
    "Ratios": "Fractions and Decimals",
    "Profit and Loss": "Percentages",
}
NEW_BANKS = (
    "linear_search_pilot.json", "binary_search.json", "sorting_algorithms.json",
    "fractions_and_decimals.json", "profit_and_loss.json",
)
REVISIONS = {
    "demo-v1-arrays-04": {
        "prompt": (
            "A fixed-capacity contiguous array stores n > 0 items at indices 0 through n - 1, "
            "and index n is free. Which operation requires shifting all n existing items one position "
            "right to preserve their order?"
        ),
        "explanation": (
            "Front insertion moves each of the n items one slot right. "
            "Constant-cost moves take Θ(n) time even with spare capacity."
        ),
    },
    "demo-v1-ratios-01": {"prompt": "Write the ratio 18:24 in lowest whole-number terms."},
    "demo-v1-ratios-04": {
        "prompt": "Which ratio is greater when expressed as first quantity divided by second, 3:5 or 5:8?",
        "options": ["3:5", "5:8", "They are equal", "The ratios cannot be compared"],
        "correct_answer": "5:8",
        "explanation": "The ratios are 24/40 and 25/40, respectively, so 5:8 is greater.",
    },
    "demo-v1-ratios-06": {
        "prompt": (
            "Table A has (x, y) pairs (2, 6), (4, 12), and (8, 24). Table B has (2, 24), "
            "(4, 12), and (8, 6). Which relationships fit the listed values?"
        ),
        "options": ["A inverse, B direct", "Both direct", "A direct, B inverse", "Both inverse"],
        "correct_answer": "A direct, B inverse",
        "explanation": "In A, y/x is always 3. In B, xy is always 48.",
    },
    "demo-v1-ratios-11": {
        "prompt": (
            "Eight identical pumps empty a full tank in 6 hours at constant rates. They run for "
            "2 hours, then two pumps stop. How much longer do the six remaining pumps need?"
        ),
        "options": ["4 h", "5 h 20 min", "6 h", "8 h"],
        "correct_answer": "5 h 20 min",
        "explanation": "The tank needs 48 pump-hours. After 16 have been used, 32 remain. "
                       "Dividing 32 by 6 gives 5 1/3 hours, or 5 h 20 min.",
    },
}


def curriculum_questions():
    """Keep the familiar demo topics available alongside the 96 curriculum questions."""
    rows = []
    for row in demo_questions():
        original_id = row["dataset_id"]
        if original_id in REVISIONS:
            row = {**row, **REVISIONS[original_id],
                   "dataset_id": original_id.replace("demo-v1-", "curriculum-v1-", 1)}
        rows.append(row)
    for filename in NEW_BANKS:
        rows.extend(json.loads((DATA / filename).read_text(encoding="utf-8")))

    target = [row for row in rows if row["topic"] in TOPICS]
    expected = Counter({(topic, difficulty): 4 for topic in TOPICS
                        for difficulty in ("easy", "medium", "hard")})
    if Counter((row["topic"], row["difficulty"]) for row in target) != expected:
        raise ValueError("Each curriculum topic must have four questions per difficulty.")
    if len({row["dataset_id"] for row in rows}) != len(rows):
        raise ValueError("Duplicate question dataset ID.")
    if len({row["prompt"].strip().casefold() for row in rows}) != len(rows):
        raise ValueError("Duplicate question prompt.")
    for row in target:
        options = {option.strip().casefold() for option in row["options"]}
        if (len(row["options"]) != 4 or len(options) != 4 or "" in options
                or row["options"].count(row["correct_answer"]) != 1
                or not row["prompt"].strip() or not row["explanation"].strip()
                or not 0 < row["estimated_solving_time_seconds"] <= 3600):
            raise ValueError(f"Invalid question {row['dataset_id']}.")
    return rows


def benchmark_forms(rows):
    """Pair two 12/12/6 forms while leaving practice in every topic/difficulty."""
    pools = defaultdict(list)
    for row in rows:
        if row["topic"] in TOPICS:
            pools[row["topic"], row["difficulty"]].append(row["dataset_id"])
    benchmark, reassessment = [], []
    for index, topic in enumerate(TOPICS):
        easy = 2 if index % 2 == 0 else 1
        hard = 0 if index % 4 == 3 else 1
        for difficulty, first, second in (
            ("easy", easy, 3 - easy), ("medium", 3 - easy, easy), ("hard", hard, hard),
        ):
            pool = pools[topic, difficulty]
            benchmark.extend(pool[:first])
            reassessment.extend(pool[first:first + second])
    return {"benchmark": benchmark, "reassessment": reassessment}
