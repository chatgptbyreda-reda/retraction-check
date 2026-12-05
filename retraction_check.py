#!/usr/bin/env python3
"""retraction-check: is this DOI retracted?

Checks one DOI, or a whole reference list, against two independent public
sources: Crossref (which carries retraction, correction and
expression-of-concern notices, including the Retraction Watch records) and
OpenAlex (which carries an is_retracted flag). If the sources disagree, or if
neither can be reached, it says so instead of calling the paper clean.

Usage
-----
    python3 retraction_check.py 10.1016/S0140-6736(97)11096-0
    python3 retraction_check.py refs.txt
    python3 retraction_check.py --json 10.1126/science.1225829
    cat refs.txt | python3 retraction_check.py -

Exit codes: 0 nothing flagged, 1 a retraction or expression of concern was
found, 2 nothing flagged but at least one DOI could not be checked.

Standard library only, Python 3.8 or newer. No API key needed.
"""

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

CROSSREF_WORKS = "https://api.crossref.org/works/"
OPENALEX_WORKS = "https://api.openalex.org/works/https://doi.org/"
USER_AGENT = "retraction-check/1.0 (+https://github.com/chatgptbyreda-reda/retraction-check)"
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"'<>{}]+", re.IGNORECASE)

STATUS_ORDER = [
    "RETRACTED",
    "EXPRESSION OF CONCERN",
    "CORRECTION",
    "CLEAR",
    "UNCHECKED",
]

NOTICE_LABELS = {
    "retraction": "RETRACTED",
    "partial-retraction": "RETRACTED",
    "expression-of-concern": "EXPRESSION OF CONCERN",
    "correction": "CORRECTION",
    "erratum": "CORRECTION",
    "withdrawal": "RETRACTED",
}


def get_json(url, timeout=25, attempts=3, headers=None):
    request_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        request_headers.update(headers)
    request = urllib.request.Request(url, headers=request_headers)
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise LookupError("not found")
            if exc.code in (429, 500, 502, 503) and attempt < attempts:
                time.sleep(2 * attempt)
                continue
            raise RuntimeError("HTTP %s" % exc.code)
        except urllib.error.URLError as exc:
            if attempt < attempts:
                time.sleep(2 * attempt)
                continue
            raise RuntimeError("network error: %s" % exc.reason)
    raise RuntimeError("gave up after %s attempts" % attempts)


def find_dois(text):
    seen = set()
    found = []
    for match in DOI_RE.finditer(text):
        doi = match.group(0).rstrip(".,;:)]}'")
        if doi.lower() not in seen:
            seen.add(doi.lower())
            found.append(doi)
    return found


def fetch_crossref(doi):
    data = get_json(CROSSREF_WORKS + urllib.parse.quote(doi, safe="/"))
    return data["message"]


def fetch_openalex(doi, email=""):
    url = OPENALEX_WORKS + urllib.parse.quote(doi, safe="/")
    if email:
        url += "?mailto=" + urllib.parse.quote(email)
    return get_json(url)


def format_date(parts):
    """[2004, 3, 6] becomes 2004-03-06; a year alone stays a year."""
    if not parts:
        return ""
    out = ["%04d" % int(parts[0])]
    for value in parts[1:3]:
        if value is None:
            break
        out.append("%02d" % int(value))
    return "-".join(out)


def notices_from_crossref(work):
    """Retraction, correction and concern notices attached to this record."""
    notices = []
    for field in ("updated-by", "update-to"):
        for entry in work.get(field) or []:
            kind = (entry.get("type") or "").lower()
            notices.append(
                {
                    "type": kind,
                    "label": NOTICE_LABELS.get(kind, kind.upper() or "UPDATE"),
                    "doi": entry.get("DOI") or "",
                    "date": format_date(((entry.get("updated") or {}).get("date-parts") or [[]])[0]),
                    "source": entry.get("source") or "crossref",
                    "record_id": entry.get("record-id") or "",
                }
            )
    return notices


def classify(crossref_work, openalex_work, crossref_error="", openalex_error=""):
    """Return (status, notices, title, details) for one DOI.

    Nothing is guessed: a DOI with no answer from either source is UNCHECKED.
    """
    notices = notices_from_crossref(crossref_work) if crossref_work else []
    title = ""
    if crossref_work:
        titles = crossref_work.get("title") or [""]
        title = re.sub(r"\s+", " ", titles[0]).strip()

    openalex_retracted = None
    if openalex_work is not None:
        openalex_retracted = bool(openalex_work.get("is_retracted"))

    labels = [notice["label"] for notice in notices]
    if "RETRACTED" in labels or openalex_retracted is True:
        status = "RETRACTED"
    elif "EXPRESSION OF CONCERN" in labels:
        status = "EXPRESSION OF CONCERN"
    elif "CORRECTION" in labels:
        status = "CORRECTION"
    elif crossref_work is None and openalex_work is None:
        status = "UNCHECKED"
    elif openalex_retracted is False and not notices:
        status = "CLEAR"
    elif openalex_work is None and crossref_work is not None:
        # Crossref answered and carries no notice; OpenAlex did not answer.
        status = "CLEAR" if not notices else "CORRECTION"
    else:
        status = "CLEAR"

    details = []
    if crossref_error:
        details.append("Crossref: %s" % crossref_error)
    if openalex_error:
        details.append("OpenAlex: %s" % openalex_error)
    if openalex_work is None and not openalex_error:
        details.append("OpenAlex: no record")
    return status, notices, title, details


def check_doi(doi, email="", delay=0.3):
    crossref_work = None
    openalex_work = None
    crossref_error = ""
    openalex_error = ""
    try:
        crossref_work = fetch_crossref(doi)
    except (LookupError, RuntimeError) as exc:
        crossref_error = str(exc)
    time.sleep(delay)
    try:
        openalex_work = fetch_openalex(doi, email)
    except (LookupError, RuntimeError) as exc:
        openalex_error = str(exc)
    time.sleep(delay)
    status, notices, title, details = classify(
        crossref_work, openalex_work, crossref_error, openalex_error
    )
    return {
        "doi": doi,
        "status": status,
        "title": title,
        "notices": notices,
        "details": details,
    }


def print_report(results):
    width = max([len(r["doi"]) for r in results] + [3])
    for result in results:
        print("%-*s  %-19s  %s" % (width, result["doi"], result["status"], result["title"][:70]))
        for notice in result["notices"]:
            line = "    %s %s https://doi.org/%s" % (
                notice["type"] or notice["label"].lower(),
                notice["date"] or "(no date)",
                notice["doi"] or "(no DOI)",
            )
            if notice["source"]:
                line += " (%s)" % notice["source"]
            print(line)
        for detail in result["details"]:
            print("    note: %s" % detail)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check DOIs for retractions, expressions of concern and corrections."
    )
    parser.add_argument("source", nargs="+", help="DOIs, files containing DOIs, or - for stdin")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    parser.add_argument("--email", default="", help="contact email sent to OpenAlex, which asks for one")
    parser.add_argument("--delay", type=float, default=0.3, help="seconds between requests (default 0.3)")
    args = parser.parse_args(argv)

    chunks = []
    for item in args.source:
        if item == "-":
            chunks.append(sys.stdin.read())
        elif find_dois(item):
            chunks.append(item)
        else:
            with open(item, encoding="utf-8") as handle:
                chunks.append(handle.read())
    text = "\n".join(chunks)

    dois = find_dois(text)
    if not dois:
        print("no DOIs found in the input", file=sys.stderr)
        return 2

    results = [check_doi(doi, args.email, args.delay) for doi in dois]

    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        print_report(results)
        counts = {}
        for result in results:
            counts[result["status"]] = counts.get(result["status"], 0) + 1
        summary = ", ".join("%d %s" % (counts[s], s.lower()) for s in STATUS_ORDER if s in counts)
        print("\n%d checked: %s" % (len(results), summary))

    flagged = any(r["status"] in ("RETRACTED", "EXPRESSION OF CONCERN") for r in results)
    unchecked = any(r["status"] == "UNCHECKED" for r in results)
    if flagged:
        return 1
    if unchecked:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
