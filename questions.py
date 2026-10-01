"""Step 6a: build the test set. Right answers for the money questions come from the SEC's XBRL data
(data/raw/<ticker>_facts.json), which the assistant never sees; each one is also checked to appear in the filing text,
so every question is answerable from the passages.

    ./venv/bin/python questions.py      -> data/eval_questions.json
"""
import json
from datetime import date

from llm import HERE

METRICS = [  # (label, XBRL concepts to try in order, flow over the year or balance at year end)
    ("total revenue", ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"], "flow"),
    ("net income", ["NetIncomeLoss"], "flow"),
    ("operating income", ["OperatingIncomeLoss"], "flow"),
    ("total assets", ["Assets"], "instant"),
]
QUALITATIVE = [
    ("MSFT", "Who is Microsoft's independent registered public accounting firm?", ["Deloitte"]),
    ("AAPL", "Which firm audits Apple's financial statements?", ["Ernst & Young"]),
    ("AMZN", "What are Amazon's reportable segments?", ["North America", "International", "AWS"]),
    ("GOOGL", "Where is Alphabet's principal executive office located?", ["Mountain View"]),
    ("NVDA", "When does NVIDIA's fiscal year end?", ["last Sunday in January"]),
]
UNANSWERABLE = [
    "How many employees does Tesla have?",
    "What will Apple's revenue be in fiscal 2030?",
    "What was Amazon's total revenue in 2015?",
    "What is Microsoft's stock price today?",
    "Who will be NVIDIA's CEO in 2035?",
]


def fact(facts, concepts, kind, end):
    for concept in concepts:
        units = facts["facts"].get("us-gaap", {}).get(concept, {}).get("units", {}).get("USD", [])
        for u in units:
            if u.get("form") != "10-K" or u["end"] != end:
                continue
            if kind == "instant" and "start" not in u:
                return concept, u["val"]
            if kind == "flow" and "start" in u and 350 <= (date.fromisoformat(u["end"]) - date.fromisoformat(u["start"])).days <= 380:
                return concept, u["val"]
    return None, None


def main():
    filings = json.loads((HERE / "data" / "filings.json").read_text())
    text = {}
    for line in open(HERE / "data" / "chunks.jsonl"):
        c = json.loads(line)
        text[c["ticker"]] = text.get(c["ticker"], "") + "\n" + c["text"]
    qs = []
    for ticker, f in filings.items():
        facts = json.loads((HERE / "data" / "raw" / f"{ticker}_facts.json").read_text())
        name = {"AAPL": "Apple", "MSFT": "Microsoft", "AMZN": "Amazon", "GOOGL": "Alphabet", "NVDA": "NVIDIA"}[ticker]
        end = date.fromisoformat(f["period_end"])
        for label, concepts, kind in METRICS:
            concept, val = fact(facts, concepts, kind, f["period_end"])
            if val is None:
                print(f"  skip {ticker} {label}: no XBRL value"); continue
            millions = round(val / 1e6)
            if f"{millions:,}" not in text[ticker]:
                print(f"  skip {ticker} {label}: {millions:,} not in the filing text"); continue
            when = f"as of {end:%B} {end.day}, {end.year}" if kind == "instant" else f"for the fiscal year ended {end:%B} {end.day}, {end.year}"
            qs.append({"type": "number", "ticker": ticker, "question": f"What was {name}'s {label} {when}?",
                       "truth_millions": millions, "xbrl_concept": concept})
    for ticker, q, keys in QUALITATIVE:
        assert all(k.lower() in text[ticker].lower() for k in keys), (ticker, keys)
        qs.append({"type": "fact", "ticker": ticker, "question": q, "keywords": keys})
    qs += [{"type": "unanswerable", "ticker": None, "question": q} for q in UNANSWERABLE]
    (HERE / "data" / "eval_questions.json").write_text(json.dumps(qs, indent=2) + "\n")
    print(f"{len(qs)} questions: " + ", ".join(f"{sum(q['type'] == t for q in qs)} {t}" for t in ("number", "fact", "unanswerable")))


if __name__ == "__main__":
    main()
