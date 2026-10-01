"""Step 1: download the latest 10-K of five companies from SEC EDGAR, plus their XBRL financial facts.

    ./venv/bin/python download.py

data/raw/<ticker>.htm         the 10-K document itself (what the assistant reads)
data/raw/<ticker>_facts.json  the SEC's structured financial data (used only to grade answers, never shown to the model)
data/filings.json             which filing each company came from (committed)
The SEC asks automated clients to identify themselves with a contact address in the User-Agent.
"""
import json
import ssl
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE / "data" / "raw"
UA = "Rishit Mathur rishitmathur1@gmail.com"
COMPANIES = {"AAPL": "0000320193", "MSFT": "0000789019", "AMZN": "0001018724", "GOOGL": "0001652044", "NVDA": "0001045810"}
CTX = ssl.create_default_context(cafile="/etc/ssl/cert.pem" if Path("/etc/ssl/cert.pem").exists() else None)


def get(url):
    time.sleep(0.2)                                   # well under the SEC's 10 requests/second
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    return urllib.request.urlopen(req, timeout=120, context=CTX).read()


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    filings = {}
    for ticker, cik in COMPANIES.items():
        sub = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik}.json"))
        r = sub["filings"]["recent"]
        i = r["form"].index("10-K")                   # newest first, so the first 10-K is the latest
        acc = r["accessionNumber"][i]
        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/{r['primaryDocument'][i]}"
        (RAW / f"{ticker}.htm").write_bytes(get(url))
        (RAW / f"{ticker}_facts.json").write_bytes(get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"))
        filings[ticker] = {"company": sub["name"], "cik": cik, "accession": acc, "filed": r["filingDate"][i],
                           "period_end": r["reportDate"][i], "url": url}
        print(f"{ticker}: {sub['name']}, 10-K for period ending {r['reportDate'][i]}, "
              f"{(RAW / f'{ticker}.htm').stat().st_size / 1e6:.1f} MB")
    (HERE / "data" / "filings.json").write_text(json.dumps(filings, indent=2) + "\n")


if __name__ == "__main__":
    main()
