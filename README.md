# Ask the 10-K: retrieval-augmented answers from SEC filings

An assistant that answers questions from five companies' latest annual reports (10-K filings from SEC EDGAR: Apple,
Microsoft, Amazon, Alphabet, NVIDIA), cites the passage behind every fact, and says when the filings don't contain the
answer. It's graded on a 30-question test set whose right answers come from the SEC's own structured financial data.

**Demo (recorded answers, no live API):** [demo/index.html](demo/index.html) · [build log](https://mrrishit909.github.io/projects/sec-10k-rag/)

## How it works

1. `download.py`: latest 10-K per company plus its XBRL "company facts" (used only for grading).
2. `parse.py`: HTML to text (hidden iXBRL header skipped, each table row kept on one line), sections labelled
   (Item 1A Risk Factors, Item 7 MD&A, ...), cut into 730 passages of about 2,400 characters with one paragraph of overlap.
3. `index.py`: one embedding per passage (`text-embedding-3-small`, $0.0073 for all of them).
4. `search.py`: keyword (BM25), meaning (embeddings) or hybrid search, restricted to a company when the question names one.
5. `ask.py`: the top 6 passages go to `gpt-5.4-mini` with strict rules (passages only, cite ids, a figure in millions,
   `found: false` when the answer isn't there) and a JSON schema for the reply.
6. `questions.py` + `evaluate.py`: the test set and its grading. `check.py` re-checks the saved results offline.
7. `demo.py`: records answers for the static demo page.

## Results (`results/`)

| | |
|---|---|
| Money questions (graded against XBRL, within 0.5%) | 20/20 |
| Their citations contain the figure | 20/20 |
| Fact questions | 5/5 |
| Questions it should refuse | 5/5 |
| Cost / time for all 30 | $0.10 / 50 s |

Search recall on the 25 answerable questions (answer in the top 6 passages): keyword 56%, hybrid 84%, **meaning 100%**,
so `ask.py` uses meaning search. I expected hybrid to win; on these filings keyword matching mostly added noise.

**Limits.** 30 direct questions is a small, friendly test. The demo includes a real miss: Alphabet's 2025 capital
expenditures ($91,447 million) sit in the cash-flow statement as "purchases of property and equipment", so a question
that says "capital expenditures" didn't retrieve them, and the assistant declined rather than guess.

## Run it

```
python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
echo "OPENAI_API_KEY=..." > .env          # never committed
./venv/bin/python download.py && ./venv/bin/python parse.py && ./venv/bin/python index.py
./venv/bin/python ask.py "What was Amazon's operating income in 2025?"
./venv/bin/python evaluate.py               # ~ $0.10
./venv/bin/python check.py                  # free, offline
```
Standard library plus numpy; the OpenAI API is called over plain HTTPS (`llm.py`), which also tallies tokens and cost.

## Data

SEC EDGAR filings and XBRL company facts (public). Requests identify themselves with a contact address, as the SEC asks.

## Not done

- No query rewriting or finance-synonym expansion (the capex miss above).
- No reranker, and no multi-hop questions (comparing companies, computing ratios).
- The website shows recorded answers only; a live version would need a small server to keep the key private.
