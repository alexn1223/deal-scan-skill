#!/usr/bin/env python3
"""Render dossier.md and gaps.md from findings.json.

The dossier is a rendering of findings.json, never a separate document. Every
quotation it prints comes from a source record, which is what lets rule R7 run
the check in the other direction: a quotation in the dossier with no matching
record fails the run.

The renderer writes scaffold text, counts and field values; it never paraphrases,
never adds a connective, and never comments. The summary at the top is counts
only. Standard library only.

Language. With no --labels the dossier is in English, byte for byte as before. With
--labels labels.json (a translation of references/labels.en.json) every fixed string,
the disclaimer and the credit come from that file, and, when its "language" is not
English, each claim and gap renders its `statement_local` / `item_local` /
`searched_local` in place of the English field.
The English fields stay in findings.json: they are what the gate checks.
"""

import argparse
import json
import os
import re
import string
import sys
from datetime import datetime
from urllib.parse import urlparse

SECTION_ORDER = ["scope", "existence", "funding", "people", "traction", "market",
                 "competitors", "footprint", "web3"]
CLASS_ORDER = ["registry", "primary-third", "press", "primary-self",
               "aggregator", "social", "archive"]
GAP_KIND_ORDER = ("blocked", "not-checkable", "not-found")

# One line, at the very end of every dossier. validate_output.py rule R11 checks
# that it is there and that Fish Network is named nowhere else in authored text.
CREDIT = ("*Made with deal-scan, a free research skill from "
          "[Fish Network](https://fishnetwork.co) — customisable private asset "
          "investment infrastructure.*")
# A translated credit keeps these exact bytes: the name in Latin script and the link.
CREDIT_ANCHOR = "[Fish Network](https://fishnetwork.co)"

# Every fixed string the renderer writes. With no --labels this table is used as is
# and the output is byte-identical to the English renders in samples/. A --labels
# file must carry every key (a missing key would silently fall back to English, which
# is the mixed-language bug this table exists to prevent) and no unknown key.
# Templates take named fields only; write them so a number needs no grammatical
# agreement in languages that inflect for it ("Findings: {n}" rather than "{n} items").
LABELS = {
    "language": "en",
    "title": "Deal scan: {target}",
    "header": ("Desk research from public sources · {date} · {findings} findings · "
               "{sources} sources, every quotation checked against the live page"),
    "months": ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "date_format": "{day} {month} {year}",
    "date_missing": "date not recorded",
    "at_a_glance": "At a glance",
    "col_section": "Section",
    "col_findings": "Findings",
    "col_sources": "Sources",
    "ring_count": "ring {ring}: {n}",
    "sources_by_kind": "Sources by kind:",
    "where_disagree": "Where sources disagree:",
    "disagree_count_one": "{n} finding, listed under Disagreements.",
    "disagree_count_other": "{n} findings, listed under Disagreements.",
    "unresolved": "Looked for and not resolved:",
    "unresolved_count": "{n} items{kinds}, listed in the gaps file.",
    "kind_count": "{n} {kind}",
    "gap_kinds": {"blocked": "blocked", "not-checkable": "not-checkable",
                  "not-found": "not-found"},
    "how_to_read": "How to read this",
    "how_to_read_text": (
        "Each finding is a statement in bold, then the exact words of its source "
        "and a link. The tag says what kind of source it is. `primary-self` means "
        "the company said it, which shows it was said, not that it is so. "
        "`primary-third` means a counterparty (an investor, customer or partner) "
        "said it about the company. `registry` means an official body recorded it. "
        "Where two sources disagree, both are shown and neither is picked. "
        "This document makes no judgement about the company, the people or the deal."),
    "sections": {
        "scope":       "Operating scope",
        "existence":   "Identity and filings",
        "funding":     "Funding history",
        "people":      "People",
        "traction":    "Product and traction",
        "market":      "Market",
        "competitors": "Competitors",
        "footprint":   "Digital footprint",
        "web3":        "On-chain",
    },
    "scope_note": ("The field and the countries this scan worked to. A working "
                   "definition agreed at the start of the run, not a fact about the "
                   "company."),
    "empty_section": "No findings returned for this section in this run.",
    "rings": {"1": "Ring 1 — does the same thing",
              "2": "Ring 2 — competes for the same customer",
              "3": "Ring 3 — operates in the same field"},
    "ring_heading": "{ring} · {n} found",
    "sources_disagree": "sources disagree",
    "disagreements": "Disagreements",
    "disagreement_sources": "Sources:",
    "no_disagreements": "None recorded among the findings above.",
    "could_not_find": "Could not find",
    "could_not_find_line": "{n} items, in `{file}`: {kinds}.",
    "run_details": "Run details",
    "run_line": ("`branch: {branch}` · `tier {tier}` · `started {started}` · "
                 "`verified {verified}` · `{fetches} fetches`"),
    "disclaimer_heading": "Disclaimer",
    "disclaimer": None,   # None: read references/disclaimer.md (or --disclaimer)
    "credit": CREDIT,
    "gaps_title": "Could not find: {target}",
    "gaps_intro": (
        "Three kinds, and they are not the same thing. `not-found` means searched with no "
        "match. `blocked` means the source exists and could not be reached. `not-checkable` "
        "means no public source of this kind exists for this jurisdiction."),
    "searched_line": "Searched: {list}.",
}


def placeholders(template):
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


def load_labels(path):
    """Read a labels file and check it against the built-in table, key for key."""
    with open(path, encoding="utf-8") as fh:
        got = json.load(fh)
    problems = []
    missing = sorted(set(LABELS) - set(got))
    unknown = sorted(set(got) - set(LABELS))
    if missing:
        problems.append(f"missing keys: {', '.join(missing)}")
    if unknown:
        problems.append(f"unknown keys: {', '.join(unknown)}")
    for key in ("gap_kinds", "sections", "rings"):
        if key in got and set(got[key]) != set(LABELS[key]):
            problems.append(f"{key} must have exactly the keys "
                            f"{sorted(LABELS[key])}")
    for key, value in LABELS.items():
        if isinstance(value, str) and isinstance(got.get(key), str):
            want, have = placeholders(value), placeholders(got[key])
            if want != have:
                problems.append(f"{key} must use the fields {sorted(want)}, "
                                f"not {sorted(have)}")
    if "months" in got and len(got["months"]) != 12:
        problems.append("months must list 12 names")
    if not isinstance(got.get("disclaimer"), str) or not got["disclaimer"].strip():
        problems.append("disclaimer must be the full translated text of "
                        "references/disclaimer.md")
    credit = got.get("credit", "")
    if CREDIT_ANCHOR not in credit or "\n" in credit:
        problems.append(f"credit must be one line containing {CREDIT_ANCHOR} exactly: "
                        "Fish Network stays in Latin script and keeps its link")
    if problems:
        raise SystemExit(f"labels file {path}: " + "; ".join(problems))
    return got


_WS = re.compile(r"\s+")


def flat(text):
    """One line. A quote carrying a newline would break out of its blockquote."""
    return _WS.sub(" ", str(text)).strip()


def domain(url):
    host = urlparse(url).netloc or url
    return host[4:] if host.startswith("www.") else host


def nice_date(stamp, lab):
    try:
        d = datetime.strptime(stamp[:10], "%Y-%m-%d")
        return lab["date_format"].format(day=d.day, month=lab["months"][d.month - 1],
                                         year=d.year)
    except (ValueError, TypeError):
        return stamp or lab["date_missing"]


def cite(src):
    return f"> “{flat(src['quote'])}” — [{domain(src['url'])}]({src['url']})"


def statement(claim, local):
    """The localised statement when rendering in another language, else the English
    one. The gate checks the English `statement` either way; see validate_output R5."""
    if local:
        return claim.get("statement_local") or claim["statement"]
    return claim["statement"]


def kind_name(kind, lab):
    """A gap kind in the reader's language, keeping the machine tag when translated."""
    name = lab["gap_kinds"][kind]
    return kind if name == kind else f"{name} `{kind}`"


def kind_counts(gaps, lab):
    tally = {}
    for g in gaps:
        tally[g["kind"]] = tally.get(g["kind"], 0) + 1
    return ", ".join(lab["kind_count"].format(n=v, kind=kind_name(k, lab))
                     for k, v in sorted(tally.items()))


def render_claim(claim, lab, local):
    classes = sorted({s.get("source_class", "?") for s in claim.get("sources", [])},
                     key=lambda c: CLASS_ORDER.index(c) if c in CLASS_ORDER else 99)
    label = " · ".join(f"`{c}`" for c in classes)
    flag = f" · **{lab['sources_disagree']}**" if claim.get("conflict") else ""
    out = [f"**{flat(statement(claim, local))}**  ", f"{label}{flag}", ""]
    for src in claim.get("sources", []):
        out.append(cite(src))
        out.append(">")
    if out[-1] == ">":
        out.pop()
    out.append("")
    return out


def summary(run, claims, gaps, by_block, sections, lab):
    L = [f"## {lab['at_a_glance']}", "",
         f"| {lab['col_section']} | {lab['col_findings']} | {lab['col_sources']} |",
         "|---|---:|---:|"]
    for block, title in sections:
        items = by_block.get(block, [])
        n_src = sum(len(c.get("sources", [])) for c in items)
        if block == "competitors" and items:
            rings = " · ".join(
                lab["ring_count"].format(ring=r, n=sum(1 for c in items if c.get("ring") == r))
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
    L.append(f"**{lab['sources_by_kind']}** " + " · ".join(f"{tally[k]} `{k}`" for k in kinds))
    L.append("")
    n_conf = sum(1 for c in claims if c.get("conflict"))
    count = lab["disagree_count_one" if n_conf == 1 else "disagree_count_other"]
    L.append(f"**{lab['where_disagree']}** " + count.format(n=n_conf))
    L.append("")
    parts = kind_counts(gaps, lab)
    L.append(f"**{lab['unresolved']}** "
             + lab["unresolved_count"].format(n=len(gaps),
                                              kinds=f" ({parts})" if parts else ""))
    L.append("")
    L += [f"### {lab['how_to_read']}", "", lab["how_to_read_text"], ""]
    return L


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--findings", required=True)
    ap.add_argument("--dossier", required=True)
    ap.add_argument("--gaps", required=True)
    ap.add_argument("--disclaimer")
    ap.add_argument("--labels", help="labels.json in the user's language; every fixed "
                    "string, the disclaimer and the credit. Omit for English.")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    lab = load_labels(args.labels) if args.labels else LABELS
    # `local` switches statements and gap items to their *_local fields. It follows
    # the labels file's language, so the scaffold and the content always come out
    # in the same language.
    local = not str(lab["language"]).lower().startswith("en")
    if lab["disclaimer"] is None:
        disc_path = args.disclaimer or os.path.join(here, "..", "references", "disclaimer.md")
        with open(disc_path, encoding="utf-8") as fh:
            disclaimer = fh.read().strip()
    else:
        disclaimer = lab["disclaimer"].strip()

    with open(args.findings, encoding="utf-8") as fh:
        doc = json.load(fh)
    run, claims, gaps = doc["run"], doc["claims"], doc.get("gaps", [])

    if local:
        untranslated = ([c.get("id", "?") for c in claims if not c.get("statement_local")]
                        + [g.get("item", "?")[:40] for g in gaps if not g.get("item_local")])
        if untranslated:
            print(f"warning: {len(untranslated)} claims or gaps have no *_local text and "
                  f"render in English: {', '.join(untranslated[:5])}", file=sys.stderr)

    by_block = {}
    for c in claims:
        by_block.setdefault(c["block"], []).append(c)
    # The on-chain section belongs to the web3 branch; every other section keeps its
    # heading even when empty, because a dropped heading hides that nothing was found.
    sections = [(b, lab["sections"][b]) for b in SECTION_ORDER
                if b != "web3" or run.get("branch") == "web3" or by_block.get("web3")]

    n_src = sum(len(c.get("sources", [])) for c in claims)
    L = [f"# {lab['title'].format(target=run['target'])}", "",
         lab["header"].format(date=nice_date(run.get("started_at", ""), lab),
                              findings=len(claims), sources=n_src), ""]
    L += summary(run, claims, gaps, by_block, sections, lab)

    for block, title in sections:
        items = by_block.get(block, [])
        L += [f"## {title}", ""]
        if block == "scope" and items:
            L += [lab["scope_note"], ""]
        if not items:
            L += [lab["empty_section"], ""]
            continue
        if block == "competitors":
            for ring in (1, 2, 3):
                inring = [c for c in items if c.get("ring") == ring]
                heading = lab["ring_heading"].format(ring=lab["rings"][str(ring)],
                                                     n=len(inring))
                L += [f"### {heading}", ""]
                for c in inring:
                    L += render_claim(c, lab, local)
        else:
            for c in items:
                L += render_claim(c, lab, local)

    conflicts = [c for c in claims if c.get("conflict")]
    L += [f"## {lab['disagreements']}", ""]
    if conflicts:
        for c in conflicts:
            links = ", ".join(f"[{domain(s['url'])}]({s['url']})" for s in c["sources"])
            L.append(f"- {flat(statement(c, local))} {lab['disagreement_sources']} {links}")
        L.append("")
    else:
        L += [lab["no_disagreements"], ""]

    L += [f"## {lab['could_not_find']}", "",
          lab["could_not_find_line"].format(n=len(gaps), file=os.path.basename(args.gaps),
                                            kinds=kind_counts(gaps, lab)), ""]

    L += [f"## {lab['run_details']}", "",
          lab["run_line"].format(branch=run.get("branch", "?"), tier=run.get("tier", "?"),
                                 started=run.get("started_at", "?"),
                                 verified=run.get("verified_at", "?"),
                                 fetches=run.get("fetch_count", "?")), ""]

    L += [f"## {lab['disclaimer_heading']}", "", disclaimer, "", "---", "",
          lab["credit"], ""]

    with open(args.dossier, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))

    G = [f"# {lab['gaps_title'].format(target=run['target'])}", "", lab["gaps_intro"], ""]
    for kind in GAP_KIND_ORDER:
        items = [g for g in gaps if g["kind"] == kind]
        if not items:
            continue
        G += [f"## {kind_name(kind, lab)}", ""]
        for g in items:
            item = (g.get("item_local") or g["item"]) if local else g["item"]
            searched = (g.get("searched_local") or g.get("searched", [])) if local \
                else g.get("searched", [])
            G.append(f"**{flat(item)}**")
            G.append("")
            G.append(lab["searched_line"].format(list="; ".join(flat(s) for s in searched)))
            G.append("")
    with open(args.gaps, "w", encoding="utf-8") as fh:
        fh.write("\n".join(G))

    print(f"wrote {args.dossier} ({len(L)} lines) and {args.gaps} ({len(gaps)} items)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
