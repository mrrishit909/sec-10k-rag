"""Step 7: record real answers for the website demo (GitHub Pages is static, so it can't call the API live).

    ./venv/bin/python demo.py      -> demo/demo.json  (demo/index.html shows it)
"""
import json

import llm
from ask import answer
from llm import HERE
from search import Index

SHOWCASE = [
    "How much did NVIDIA spend on research and development in its latest fiscal year?",
    "What does NVIDIA say about how US export controls affect its business in China?",
    "What was Microsoft's total revenue for fiscal year 2026, and how much of it was Microsoft Cloud revenue?",
    "What are the main supply-chain risks Apple describes?",
    "What are Amazon's reportable segments, and how much operating income did AWS earn in 2025?",
    "How much did Alphabet spend on capital expenditures in 2025, and what was it mainly for?",
    "Which firm audits Apple's financial statements?",
    "How many employees does Tesla have?",
]
NOTES = {  # what a reader should take from a "not found", checked by hand against the filing text
    "How much did Alphabet spend on capital expenditures in 2025, and what was it mainly for?":
        "A real miss, and the useful kind. The figure is in the filing: $91,447 million, labelled \"Purchases of property and "
        "equipment\" in the cash-flow statement (GOOGL-0095). The words \"capital expenditures\" never sit next to the number, "
        "so search didn't return that passage, and the assistant declined instead of guessing. Fix: expand finance synonyms in the query.",
    "How many employees does Tesla have?": "Correct refusal: Tesla isn't one of the five filings.",
}


def main():
    idx = Index()
    by_id = {c["id"]: c for c in idx.chunks}
    filings = json.loads((HERE / "data" / "filings.json").read_text())
    items = []
    for q in SHOWCASE:
        before = dict(llm.spent)
        r = answer(idx, q)
        items.append({
            "question": q, "found": r["found"], "answer": r["answer"], "value_usd_millions": r["value_usd_millions"],
            "citations": [{"id": c, "company": by_id[c]["company"], "section": by_id[c]["section"], "text": by_id[c]["text"],
                           "url": filings[by_id[c]["ticker"]]["url"]} for c in r["citations"]],
            "retrieved": r["retrieved"], "note": NOTES.get(q),
            "cost_usd": round(llm.spent["usd"] - before["usd"], 5),
            "tokens": llm.spent["in_tokens"] - before["in_tokens"] + llm.spent["out_tokens"] - before["out_tokens"],
        })
        print(f"{'found' if r['found'] else 'NOT FOUND':9} ${items[-1]['cost_usd']:.4f}  {q}")
    summary = json.loads((HERE / "results" / "eval_summary.json").read_text())
    retrieval = json.loads((HERE / "results" / "retrieval.json").read_text())
    (HERE / "demo").mkdir(exist_ok=True)
    (HERE / "demo" / "demo.json").write_text(json.dumps({"model": llm.CHAT_MODEL, "embed_model": llm.EMBED_MODEL,
        "filings": filings, "items": items, "eval": summary,
        "retrieval": [r for r in retrieval if r["k"] == 6]}, indent=1) + "\n")
    print(f"recorded {len(items)} answers, ${llm.spent['usd']:.4f}")


if __name__ == "__main__":
    main()
