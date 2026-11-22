"""find_loans: the open/closed loan decision (same for both readers)."""
from .classify import classify
from .patterns import DOC_RE


def _norm_doc(s: str) -> str:
    m = DOC_RE.search(s or "")
    return f"{int(m.group(1))}/{m.group(2)}" if m else (s or "").strip()


def _when(e: dict):
    from datetime import datetime
    for fmt in ("%d-%b-%Y", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime((e.get("date") or "").strip().title(), fmt)
        except ValueError:
            pass
    m = DOC_RE.search(e.get("doc_no", ""))
    return datetime(int(m.group(2)), 1, 1) if m else None


def find_loans(entries: list[dict]) -> dict:
    for e in entries:
        e["doc_no"] = _norm_doc(e["doc_no"])
        e["kind"] = classify(e.get("nature", ""))
        e["refers_to"] = [_norm_doc(r) for r in e.get("refers_to", []) if _norm_doc(r) != e["doc_no"]]
    loans = [e for e in entries if e["kind"] == "loan"]
    closers = [e for e in entries if e["kind"] == "loan closed"]
    closed_by = {l["doc_no"]: [] for l in loans}
    loan_nos = set(closed_by)
    unmatched = []
    for c in closers:                                    # 1) the receipt names the loan's document number
        named = [r for r in c["refers_to"] if r in loan_nos]
        for r in named:
            closed_by[r].append(c["doc_no"])
        if not named:
            unmatched.append(c)
    for c in sorted(unmatched, key=lambda x: _when(x) or 0):
        # 2) some receipts name the owner's title deed instead of the loan (seen in real TNREGINET ECs):
        #    close the most recent loan registered before the receipt that is still open
        cw = _when(c)
        open_before = [l for l in loans if not closed_by[l["doc_no"]] and (cw is None or (_when(l) and _when(l) <= cw))]
        if open_before:
            target = max(open_before, key=lambda l: _when(l) or 0)
            closed_by[target["doc_no"]].append(f'{c["doc_no"]} (matched by date)')
            c["matched_by_date"] = target["doc_no"]
    out_loans = []
    for l in loans:
        status = "closed" if closed_by[l["doc_no"]] else "open"
        l["status"] = status
        out_loans.append({**l, "status": status, "closed_by": closed_by[l["doc_no"]]})
    still_unmatched = [c["doc_no"] for c in closers if not any(c["doc_no"] in s for v in closed_by.values() for s in v)]
    open_n = sum(1 for l in out_loans if l["status"] == "open")
    if not entries:
        verdict = "No documents could be read from this EC."
    elif open_n:
        verdict = f"{open_n} loan(s) with no release in this EC."
    elif out_loans:
        verdict = "All loans in this EC have a matching receipt/release."
    else:
        verdict = "No loan (mortgage) documents in this EC."
    return {"verdict": verdict, "open_loans": open_n, "loans": out_loans,
            "unmatched_closers": still_unmatched, "entries": entries}
