"""Step 2: turn each 10-K into clean text, label its sections, and cut it into passages.

    ./venv/bin/python parse.py

data/chunks.jsonl: one passage per line: id, ticker, company, section, text (~2,400 characters, cut on
paragraph boundaries, with one paragraph of overlap so a fact split across two passages is still whole in one).
"""
import json
import re
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE / "data" / "raw"
TARGET = 2400
ITEMS = {"1": "Business", "1A": "Risk Factors", "1B": "Unresolved Staff Comments", "1C": "Cybersecurity",
         "2": "Properties", "3": "Legal Proceedings", "4": "Mine Safety Disclosures", "5": "Market for Common Equity",
         "6": "Reserved", "7": "MD&A", "7A": "Market Risk", "8": "Financial Statements", "9": "Accountant Changes",
         "9A": "Controls and Procedures", "9B": "Other Information", "9C": "Foreign Jurisdictions",
         "10": "Directors and Governance", "11": "Executive Compensation", "12": "Security Ownership",
         "13": "Relationships and Independence", "14": "Accountant Fees", "15": "Exhibits", "16": "10-K Summary"}
ITEM_RE = re.compile(r"^item\s+(1[0-6]|[1-9][abc]?)\b[\s.:]*", re.I)
VOID = {"br", "img", "hr", "meta", "link", "input", "col", "area", "base", "wbr"}   # tags with no closing tag
BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "section"}


class Text(HTMLParser):
    """Visible text only. Hidden blocks (the iXBRL header) are skipped; table cells are joined with ' | '."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines, self.cur, self.hidden, self.cells, self.in_tr = [], [], 0, [], False

    def handle_starttag(self, tag, attrs):
        if self.hidden:                               # inside a hidden block: just track nesting
            self.hidden += tag not in VOID
            return
        if "display:none" in (dict(attrs).get("style") or "").replace(" ", "") or tag in ("ix:header", "script", "style"):
            self.hidden = 1 if tag not in VOID else 0
            return
        if tag == "tr":
            self.flush(); self.in_tr = True
        elif tag in ("td", "th"):
            self.flush_cell()
        elif tag in BLOCK and not self.in_tr:          # paragraphs inside a cell don't break the row
            self.flush()

    def handle_endtag(self, tag):
        if self.hidden:
            self.hidden -= 1
            return
        if tag in ("td", "th"):
            self.flush_cell()
        elif tag == "tr":
            self.flush_cell()
            row = [c + ")" if c.startswith("(") and ")" not in c else c       # "(4,901" + ")" cell -> "(4,901)"
                   for c in self.cells if c not in ("", "$", "%", ")")]
            if row:
                self.lines.append(" | ".join(row))
            self.cells, self.in_tr = [], False
        elif tag in BLOCK and not self.in_tr:
            self.flush()

    def handle_data(self, data):
        if not self.hidden:
            self.cur.append(data)

    def flush_cell(self):
        t = " ".join("".join(self.cur).split())
        if t:
            self.cells.append(t)
        self.cur = []

    def flush(self):
        if self.cells:
            return
        t = " ".join("".join(self.cur).split())
        if t:
            self.lines.append(t)
        self.cur = []


def visible_lines(html):
    p = Text()
    p.feed(html)
    p.flush()
    return [unescape(l) for l in p.lines if not re.fullmatch(r"\d{1,3}|Table of Contents", l)]   # drop page numbers


def chunks(ticker, company, lines):
    section, buf, size, n = "Cover and front matter", [], 0, 0
    out = []

    def emit():
        nonlocal n
        if size > 200:
            n += 1
            out.append({"id": f"{ticker}-{n:04d}", "ticker": ticker, "company": company, "section": section,
                        "text": "\n".join(buf)})

    for line in lines:
        m = ITEM_RE.match(line)
        if m and len(line) < 220:                     # a heading, not a sentence that mentions an item
            key = m.group(1).upper()
            if key in ITEMS:
                emit(); buf, size = [], 0
                section = f"Item {key} · {ITEMS[key]}"
        buf.append(line); size += len(line) + 1
        if size >= TARGET:
            emit()
            buf = buf[-1:] if len(buf[-1]) < TARGET // 2 else []    # one paragraph of overlap
            size = sum(len(l) + 1 for l in buf)
    emit()
    return out


def main():
    filings = json.loads((HERE / "data" / "filings.json").read_text())
    allc = []
    for ticker, f in filings.items():
        lines = visible_lines((RAW / f"{ticker}.htm").read_text(encoding="utf-8", errors="replace"))
        c = chunks(ticker, f["company"], lines)
        allc += c
        secs = sorted({x["section"] for x in c})
        print(f"{ticker}: {sum(len(l) for l in lines) / 1e3:,.0f}k chars -> {len(c)} passages, {len(secs)} sections")
    with open(HERE / "data" / "chunks.jsonl", "w") as fh:
        for c in allc:
            fh.write(json.dumps(c) + "\n")
    print(f"{len(allc)} passages -> data/chunks.jsonl")


if __name__ == "__main__":
    main()
