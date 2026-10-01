"""Step 3: embed every passage once, so search can match meaning and not just words.

    ./venv/bin/python index.py

data/embeddings.npy  one 1,536-number vector per passage (same order as data/chunks.jsonl), unit length
data/index_stats.json  tokens and dollars this cost
"""
import json

import numpy as np

import llm
from llm import HERE


def main():
    chunks = [json.loads(l) for l in open(HERE / "data" / "chunks.jsonl")]
    # the company and section go into the embedded text too, so "Apple's risk factors" lands near the right passages
    texts = [f"{c['company']} 10-K, {c['section']}\n{c['text']}" for c in chunks]
    vecs = np.array(llm.embed(texts), dtype=np.float32)
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    np.save(HERE / "data" / "embeddings.npy", vecs)
    stats = {"passages": len(chunks), "model": llm.EMBED_MODEL, **llm.spent}
    (HERE / "data" / "index_stats.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(f"{len(chunks)} passages embedded: {llm.spent['in_tokens']:,} tokens, ${llm.spent['usd']:.4f}")


if __name__ == "__main__":
    main()
