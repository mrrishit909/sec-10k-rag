"""Step 6b: score the assistant on the test set.

    ./venv/bin/python evaluate.py --retrieval     # search quality only (fractions of a cent)
    ./venv/bin/python evaluate.py                 # full run: answers, citations, refusals, cost

Search: did the top-k passages contain the right answer (the exact figure, or the fact's keywords)?
Answers: money questions are right if within 0.5% of the XBRL figure; a citation "supports" the answer if the cited
passage contains that figure; fact questions need every keyword; unanswerable questions must come back found=false.
"""
import json
import sys
import time

import llm
from ask import answer
from llm import HERE
from search import Index


def hit(passages, q):
    if q["type"] == "number":
        return any(f"{q['truth_millions']:,}" in p["text"] for p in passages)
    blob = " ".join(p["text"].lower() for p in passages)
    return all(k.lower() in blob for k in q["keywords"])


def retrieval(idx, qs, ks=(4, 6, 8, 10)):
    answerable = [q for q in qs if q["type"] != "unanswerable"]
    qvecs = llm.embed([q["question"] for q in answerable])
    rows = []
    for mode in ("keyword", "vector", "hybrid"):
        for k in ks:
            hits = sum(hit(idx.search(q["question"], k=k, mode=mode, qvec=v), q) for q, v in zip(answerable, qvecs))
            rows.append({"mode": mode, "k": k, "hits": hits, "of": len(answerable), "recall_pct": round(100 * hits / len(answerable), 1)})
    return rows


def grade(q, r, passages_by_id):
    if q["type"] == "unanswerable":
        return {"correct": not r["found"]}
    if q["type"] == "fact":
        return {"correct": r["found"] and all(k.lower() in r["answer"].lower() for k in q["keywords"])}
    v, t = r["value_usd_millions"], q["truth_millions"]
    ok = r["found"] and v is not None and abs(v - t) <= max(1, 0.005 * t)
    supported = any(f"{t:,}" in passages_by_id[c]["text"] for c in r["citations"])
    return {"correct": ok, "citation_supports": supported}


def main():
    idx = Index()
    qs = json.loads((HERE / "data" / "eval_questions.json").read_text())
    (HERE / "results").mkdir(exist_ok=True)
    rec = retrieval(idx, qs)
    (HERE / "results" / "retrieval.json").write_text(json.dumps(rec, indent=2) + "\n")
    for r in rec:
        print(f"  search {r['mode']:8} k={r['k']:<2}  {r['hits']}/{r['of']} answerable questions had the answer in the passages ({r['recall_pct']}%)")
    if "--retrieval" in sys.argv:
        print(f"cost ${llm.spent['usd']:.5f}"); return

    by_id = {c["id"]: c for c in idx.chunks}
    out, t0 = [], time.time()
    for q in qs:
        r = answer(idx, q["question"])
        out.append({**q, **r, **grade(q, r, by_id)})
        print(f"  {'OK ' if out[-1]['correct'] else 'MISS'} {q['type']:12} {q['question'][:70]}")
    summary = {"model": llm.CHAT_MODEL, "questions": len(out), "seconds": round(time.time() - t0, 1),
               "cost_usd": round(llm.spent["usd"], 4), "in_tokens": llm.spent["in_tokens"], "out_tokens": llm.spent["out_tokens"]}
    for t in ("number", "fact", "unanswerable"):
        sub = [o for o in out if o["type"] == t]
        summary[f"{t}_correct"] = f"{sum(o['correct'] for o in sub)}/{len(sub)}"
    nums = [o for o in out if o["type"] == "number"]
    summary["number_citation_supports"] = f"{sum(o['citation_supports'] for o in nums)}/{len(nums)}"
    summary["overall_correct_pct"] = round(100 * sum(o["correct"] for o in out) / len(out), 1)
    (HERE / "results" / "eval_answers.json").write_text(json.dumps(out, indent=2) + "\n")
    (HERE / "results" / "eval_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
