#!/usr/bin/env python3
"""Render dossier.md and gaps.md from findings.json.

The dossier is a rendering of findings.json, never a separate document. Every
quotation it prints comes from a source record, which is what lets rule R7 run
the check in the other direction: a quotation in the dossier with no matching
record fails the run.

The renderer writes scaffold text, counts and field values; it never paraphrases,
never adds a connective, and never comments. The summary at the top is counts
only. Standard library only.
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime
from urllib.parse import urlparse

SECTIONS = [
    ("scope",       "Operating scope"),
    ("existence",   "Identity and filings"),
    ("funding",     "Funding history"),
    ("people",      "People"),
    ("traction",    "Product and traction"),
    ("market",      "Market"),
    ("competitors", "Competitors"),
    ("footprint",   "Digital footprint"),
    ("web3",        "On-chain"),
]
RINGS = {1: "Ring 1 — does the same thing",
         2: "Ring 2 — competes for the same customer",
         3: "Ring 3 — operates in the same field"}
CLASS_ORDER = ["registry", "primary-third", "press", "primary-self",
               "aggregator", "social", "archive"]

# One line, at the very end of every dossier. validate_output.py rule R11 checks
# that it is there and that Fish Network is named nowhere else in authored text.
CREDIT = ("*Made with deal-scan, a free research skill from "
          "[Fish Network](https://fishnetwork.co) — customisable private asset "
          "investment infrastructure.*")

_WS = re.compile(r"\s+")


def flat(text):
    """One line. A quote carrying a newline would break out of its blockquote."""
    return _WS.sub(" ", str(text)).strip()


def domain(url):
    host = urlparse(url).netloc or url
    return host[4:] if host.startswith("www.") else host


def nice_date(stamp):
    try:
        d = datetime.strptime(stamp[:10], "%Y-%m-%d")
        return f"{d.day} {d.strftime('%b %Y')}"
    except (ValueError, TypeError):
        return stamp or "date not recorded"


def cite(src):
    return f"> “{flat(src['quote'])}” — [{domain(src['url'])}]({src['url']})"


def render_claim(claim):
    classes = sorted({s.get("source_class", "?") for s in claim.get("sources", [])},
                     key=lambda c: CLASS_ORDER.index(c) if c in CLASS_ORDER else 99)
    label = " · ".join(f"`{c}`" for c in classes)
    flag = " · **sources disagree**" if claim.get("conflict") else ""
    out = [f"**{flat(claim['statement'])}**  ", f"{label}{flag}", ""]
    for src in claim.get("sources", []):
        out.append(cite(src))
        out.append(">")
    if out[-1] == ">":
        out.pop()
    out.append("")
    return out


def summary(run, claims, gaps, by_block, sections):
    L = ["## At a glance", "",
         "| Section | Findings | Sources |", "|---|---:|---:|"]
    for block, title in sections:
        items = by_block.get(block, [])
        n_src = sum(len(c.get("sources", [])) for c in items)
        if block == "competitors" and items:
            rings = " · ".join(f"ring {r}: {sum(1 for c in items if c.get('ring') == r)}"
                               for r in (1, 2, 3))
            L.append(f"| {title} ({rings}) | {len(items)} | {n_src} |")
        else:
            L.append(f"| {title} | {len(items)} | {n_src} |")
    L.append("")

    tally = {}
    for c in claims:
        for s in c.get("sources", []):
            k = s.get("source_class", "?")
            tally[k] = tally.get(k, 0) + 1
    kinds = sorted(tally, key=lambda c: CLASS_ORDER.index(c) if c in CLASS_ORDER else 99)
    L.append("**Sources by kind:** " + " · ".join(f"{tally[k]} `{k}`" for k in kinds))
    L.append("")
    n_conf = sum(1 for c in claims if c.get("conflict"))
    L.append(f"**Where sources disagree:** {n_conf} "
             f"{'finding' if n_conf == 1 else 'findings'}, listed under Disagreements.")
    L.append("")
    gk = {}
    for g in gaps:
        gk[g["kind"]] = gk.get(g["kind"], 0) + 1
    parts = ", ".join(f"{v} {k}" for k, v in sorted(gk.items()))
    L.append(f"**Looked for and not resolved:** {len(gaps)} items"
             + (f" ({parts})" if parts else "") + ", listed in the gaps file.")
    L.append("")
    L += ["### How to read this", "",
          "Each finding is a statement in bold, then the exact words of its source "
          "and a link. The tag says what kind of source it is. `primary-self` means "
          "the company said it, which shows it was said, not that it is so. "
          "`primary-third` means a counterparty (an investor, customer or partner) "
          "said it about the company. `registry` means an official body recorded it. "
          "Where two sources disagree, both are shown and neither is picked. "
          "This document makes no judgement about the company, the people or the deal.",
          ""]
    return L


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--findings", required=True)
    ap.add_argument("--dossier", required=True)
    ap.add_argument("--gaps", required=True)
    ap.add_argument("--disclaimer")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    disc_path = args.disclaimer or os.path.join(here, "..", "references", "disclaimer.md")
    with open(args.findings, encoding="utf-8") as fh:
        doc = json.load(fh)
    run, claims, gaps = doc["run"], doc["claims"], doc.get("gaps", [])

    by_block = {}
    for c in claims:
        by_block.setdefault(c["block"], []).append(c)
    # The on-chain section belongs to the web3 branch; every other section keeps its
    # heading even when empty, because a dropped heading hides that nothing was found.
    sections = [(b, t) for b, t in SECTIONS
                if b != "web3" or run.get("branch") == "web3" or by_block.get("web3")]

    n_src = sum(len(c.get("sources", [])) for c in claims)
    L = [f"# Deal scan: {run['target']}", "",
         f"Desk research from public sources · {nice_date(run.get('started_at', ''))} · "
         f"{len(claims)} findings · {n_src} sources, every quotation checked against "
         "the live page", ""]
    L += summary(run, claims, gaps, by_block, sections)

    for block, title in sections:
        items = by_block.get(block, [])
        L += [f"## {title}", ""]
        if block == "scope" and items:
            L += ["The field and the countries this scan worked to. A working "
                  "definition agreed at the start of the run, not a fact about the "
                  "company.", ""]
        if not items:
            L += ["No findings returned for this section in this run.", ""]
            continue
        if block == "competitors":
            for ring in (1, 2, 3):
                inring = [c for c in items if c.get("ring") == ring]
                L += [f"### {RINGS[ring]} · {len(inring)} found", ""]
                for c in inring:
                    L += render_claim(c)
        else:
            for c in items:
                L += render_claim(c)

    conflicts = [c for c in claims if c.get("conflict")]
    L += ["## Disagreements", ""]
    if conflicts:
        for c in conflicts:
            links = ", ".join(f"[{domain(s['url'])}]({s['url']})" for s in c["sources"])
            L.append(f"- {flat(c['statement'])} Sources: {links}")
        L.append("")
    else:
        L += ["None recorded among the findings above.", ""]

    kinds = {}
    for g in gaps:
        kinds[g["kind"]] = kinds.get(g["kind"], 0) + 1
    L += ["## Could not find", "",
          f"{len(gaps)} items, in `{os.path.basename(args.gaps)}`: "
          + ", ".join(f"{v} {k}" for k, v in sorted(kinds.items())) + ".", ""]

    L += ["## Run details", "",
          f"`branch: {run.get('branch', '?')}` · `tier {run.get('tier', '?')}` · "
          f"`started {run.get('started_at', '?')}` · `verified {run.get('verified_at', '?')}` "
          f"· `{run.get('fetch_count', '?')} fetches`", ""]

    with open(disc_path, encoding="utf-8") as fh:
        L += ["## Disclaimer", "", fh.read().strip(), "", "---", "", CREDIT, ""]

    with open(args.dossier, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))

    G = [f"# Could not find: {run['target']}", "",
         "Three kinds, and they are not the same thing. `not-found` means searched with no "
         "match. `blocked` means the source exists and could not be reached. `not-checkable` "
         "means no public source of this kind exists for this jurisdiction.", ""]
    for kind in ("blocked", "not-checkable", "not-found"):
        items = [g for g in gaps if g["kind"] == kind]
        if not items:
            continue
        G += [f"## {kind}", ""]
        for g in items:
            G.append(f"**{flat(g['item'])}**")
            G.append("")
            G.append("Searched: " + "; ".join(flat(s) for s in g.get("searched", [])) + ".")
            G.append("")
    with open(args.gaps, "w", encoding="utf-8") as fh:
        fh.write("\n".join(G))

    print(f"wrote {args.dossier} ({len(L)} lines) and {args.gaps} ({len(gaps)} items)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
