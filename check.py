"""Offline check (no API calls, free): the saved results hang together.

    ./venv/bin/python check.py

- every company has passages, including its financial statements
- every money question's right answer really appears in that company's filing text
- every saved answer cites only passages that search actually returned
- re-grading the saved answers from scratch gives exactly the saved scoreboard
"""
import json
from collections import Counter

from evaluate import grade
from llm import HERE


def main():
    chunks = [json.loads(l) for l in open(HERE / "data" / "chunks.jsonl")]
    by_id = {c["id"]: c for c in chunks}
    per = Counter(c["ticker"] for c in chunks)
    assert set(per) == {"AAPL", "MSFT", "AMZN", "GOOGL", "NVDA"} and min(per.values()) > 50, per
    assert all(any("balance sheet" in c["text"].lower() and c["ticker"] == t for c in chunks) for t in per), "a company lost its statements"

    qs = json.loads((HERE / "data" / "eval_questions.json").read_text())
    text = Counter()
    for t in per:
        text[t] = "\n".join(c["text"] for c in chunks if c["ticker"] == t)
    for q in qs:
        if q["type"] == "number":
            assert f"{q['truth_millions']:,}" in text[q["ticker"]], q

    answers = json.loads((HERE / "results" / "eval_answers.json").read_text())
    summary = json.loads((HERE / "results" / "eval_summary.json").read_text())
    assert len(answers) == len(qs) == summary["questions"]
    for a in answers:
        assert set(a["citations"]) <= set(a["retrieved"]), a["question"]
        assert grade(a, a, by_id)["correct"] == a["correct"], a["question"]
    for t in ("number", "fact", "unanswerable"):
        sub = [a for a in answers if a["type"] == t]
        assert summary[f"{t}_correct"] == f"{sum(a['correct'] for a in sub)}/{len(sub)}", t

    demo = json.loads((HERE / "demo" / "demo.json").read_text())
    for it in demo["items"]:
        assert {c["id"] for c in it["citations"]} <= set(it["retrieved"]), it["question"]
    print(f"OK: {len(chunks)} passages, {len(qs)} questions re-graded to the saved scoreboard "
          f"({summary['overall_correct_pct']}%), citations all come from retrieved passages")


if __name__ == "__main__":
    main()
