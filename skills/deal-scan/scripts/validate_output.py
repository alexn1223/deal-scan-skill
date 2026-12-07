#!/usr/bin/env python3
"""Decide whether a dossier is allowed to exist.

Eleven rules, R1-R11, listed in references/output-contract.md. Any failure means
the run does not ship: either fix the dossier, or move
the offending claim into gaps.md where unsourced statements belong.

Run scripts/fetch_verify.py first — rule R4 reads the verification results it writes.

A dossier rendered in another language (render_dossier.py --labels) is gated with the
same --labels file, so R8 can find the translated Disclaimer heading. See the note
above R5 for how the no-verdict rule holds when the reader's text is not English.

Standard library only. Exit 0 if every rule passes, 1 otherwise.
"""

import argparse
import json
import os
import re
import sys

CLASSES = {"registry", "primary-self", "primary-third", "press",
           "aggregator", "social", "archive"}
REQUIRED_SOURCE_FIELDS = ("url", "quote", "fetched_at", "source_class")
GAP_KINDS = {"not-found", "blocked", "not-checkable"}
_WS = re.compile(r"\s+")
CREDIT_MARK = re.compile(r"fish\s*network|fishnetwork\.co", re.I)
CREDIT_ANCHOR = "[Fish Network](https://fishnetwork.co)"


def load_ban_list(path):
    """Read List A, List B, and an optional List C of exemptions."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    blocks = re.findall(r"```(.*?)```", text, re.S)
    if len(blocks) not in (2, 3):
        raise SystemExit(f"ban-list.md must hold 2 or 3 fenced blocks, found {len(blocks)}")
    lists = []
    for block in blocks:
        entries = [ln.strip() for ln in block.splitlines()
                   if ln.strip() and not ln.strip().startswith("#")]
        lists.append(entries)
    while len(lists) < 3:
        lists.append([])
    return lists[0], lists[1], lists[2]


QUOTED = re.compile(
    # Only unambiguous quotation delimiters. A bare ' is an apostrophe far more
    # often than a quote mark -- "Horizons' own site" is not a quotation, and
    # treating it as one produced 17 false positives on real agent output.
    r'"([^"]{15,})"'
    r"|\u201c([^\u201d]{15,})\u201d"
    r"|\u00ab([^\u00bb]{15,})\u00bb"
    r"|\u2018([^\u2019]{15,})\u2019"
    r"|\u300c([^\u300d]{15,})\u300d"      # Japanese 「…」
    r"|\u300e([^\u300f]{15,})\u300f"      # Japanese 『…』
)


def quoted_spans(text):
    return [g for m in QUOTED.finditer(text) for g in m.groups() if g]


def strip_exempt(text, exemptions):
    """Blank out terms of art before the ban lists see the text."""
    for phrase in exemptions:
        text = re.compile(re.escape(_WS.sub(" ", phrase)), re.I).sub(" ", text)
    return text


def compile_entry(entry):
    if " " in entry:
        return re.compile(re.escape(_WS.sub(" ", entry)), re.I)
    return re.compile(rf"\b{re.escape(entry)}\b", re.I)


def disclaimer_heading(heading="Disclaimer"):
    return re.compile(rf"^#{{1,6}}\s+{re.escape(heading)}(?!\w)", re.I | re.M)


def authored_text(dossier, heading_re=None):
    """Everything the skill wrote itself: not blockquotes, not the disclaimer."""
    heading_re = heading_re or disclaimer_heading()
    lines, out, in_disclaimer = dossier.splitlines(), [], False
    for line in lines:
        stripped = line.strip()
        if heading_re.match(stripped):
            in_disclaimer = True
            continue
        if in_disclaimer and stripped.startswith("#"):
            in_disclaimer = False
        if in_disclaimer or stripped.startswith(">"):
            continue
        out.append(line)
    return "\n".join(out)


_LETTER = re.compile(r"[^\W\d_]")
_LATIN = re.compile(r"[A-Za-z\u00c0-\u024f]")


def mostly_latin(text):
    """True when at least half the letters are Latin. An English pivot written in
    Cyrillic, Arabic or CJK script would make the English ban lists check nothing."""
    letters = _LETTER.findall(text)
    return bool(letters) and len(_LATIN.findall(text)) * 2 >= len(letters)


def digit_runs(text):
    """Maximal runs of digits, any script folded to ASCII. Splitting at every
    separator makes 1,200 / 1.200 / 1 200 compare equal."""
    folded = "".join(str(int(ch)) if ch.isdecimal() else ch for ch in text)
    return re.findall(r"[0-9]+", folded)


def numbers_kept(pivot, local):
    """Every number in the English pivot also appears in the local text."""
    pool = digit_runs(local)
    for run in digit_runs(pivot):
        if run in pool:
            pool.remove(run)
        else:
            return run
    return None


def blockquotes(dossier):
    return [_WS.sub(" ", ln.strip().lstrip(">").strip())
            for ln in dossier.splitlines() if ln.strip().startswith(">")]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--findings", required=True)
    ap.add_argument("--dossier", required=True)
    ap.add_argument("--gaps")
    ap.add_argument("--ban-list")
    ap.add_argument("--labels", help="the labels.json the dossier was rendered with, "
                    "when it is not in English")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    ban_path = args.ban_list or os.path.join(here, "..", "references", "ban-list.md")
    gaps_path = args.gaps or os.path.join(os.path.dirname(args.dossier), "gaps.md")

    with open(args.findings, encoding="utf-8") as fh:
        doc = json.load(fh)
    with open(args.dossier, encoding="utf-8") as fh:
        dossier = fh.read()
    heading, language = "Disclaimer", "en"
    if args.labels:
        with open(args.labels, encoding="utf-8") as fh:
            labels = json.load(fh)
        heading = labels.get("disclaimer_heading") or heading
        language = str(labels.get("language") or language)
    localised = not language.lower().startswith("en")
    heading_re = disclaimer_heading(heading)

    claims = doc.get("claims", [])
    failures = []

    def fail(rule, message):
        failures.append(f"{rule}  {message}")

    # R1 — every claim carries at least one source.
    for claim in claims:
        if not claim.get("sources"):
            fail("R1", f"claim {claim.get('id','?')!r} has no source: "
                       f"{claim.get('statement','')[:70]!r}")

    # R2/R3 — source records are complete and classed.
    for claim in claims:
        for i, src in enumerate(claim.get("sources", [])):
            where = f"claim {claim.get('id','?')} source {i}"
            for field in REQUIRED_SOURCE_FIELDS:
                if not src.get(field):
                    fail("R2", f"{where} missing {field!r}")
            cls = src.get("source_class")
            if cls and cls not in CLASSES:
                fail("R3", f"{where} has unknown source_class {cls!r}")

    # R4 — every source verified by fetch_verify.py.
    for claim in claims:
        for src in claim.get("sources", []):
            outcome = (src.get("verification") or {}).get("outcome")
            if outcome is None:
                fail("R4", f"claim {claim.get('id','?')} source not verified — "
                           "run fetch_verify.py first")
            elif outcome != "verified":
                fail("R4", f"claim {claim.get('id','?')} source {outcome}: "
                           f"{src.get('url','')[:60]}")

    # R5 — ban lists, on skill-authored text only: dossier.md and gaps.md, minus
    # blockquotes and the disclaimer.
    #
    # Other languages. The ban lists stay English and are never translated per run.
    # A claim rendered in the reader's language carries two texts: `statement`, in
    # English, which this rule checks, and `statement_local`, a faithful translation
    # of it, which the dossier shows (gaps: `item`/`item_local`, `searched`/
    # `searched_local`). We chose this English pivot over a ban list per language
    # because (1) a per-language list would be written at run time by the same model
    # whose text it checks, (2) whole-word matching breaks in languages that inflect
    # or attach particles (Russian, Arabic, Portuguese) and in languages written
    # without spaces (Japanese, Chinese), and (3) the English lists are curated and
    # tested once. The pivots are checked here whenever a *_local field exists, so
    # the check does not depend on --labels being passed. The translated text is
    # still scanned with the English lists (an untranslated "leader" is caught), and
    # R10 requires its quotations to trace to sources and its numbers to match the
    # pivot. What no script can check is that the translation adds no judgement the
    # English lacks; that rests on the orchestrator rule in SKILL.md.
    list_a, list_b, list_c = load_ban_list(ban_path)
    texts = [("dossier", dossier)]
    if os.path.exists(gaps_path):
        with open(gaps_path, encoding="utf-8") as fh:
            texts.append(("gaps", fh.read()))
    pivots = []
    for claim in claims:
        if "statement_local" in claim:
            pivots.append((f"claim {claim.get('id', '?')}", claim.get("statement", "")))
    for i, gap in enumerate(doc.get("gaps", [])):
        if "item_local" in gap or "searched_local" in gap:
            pivots.append((f"gap {i}", " ; ".join([gap.get("item", "")]
                                                  + list(gap.get("searched", [])))))
    for where, pivot in pivots:
        if not pivot.strip() or not mostly_latin(pivot):
            fail("R5", f"{where} has local text but no English pivot to check — "
                       "`statement` (or `item`) must be the English original, and "
                       "the *_local field its translation")
            continue
        texts.append((f"findings.json {where} (English pivot)", pivot))
    for where, text in texts:
        authored = strip_exempt(_WS.sub(" ", authored_text(text, heading_re)), list_c)
        for label, entries in (("A", list_a), ("B", list_b)):
            for entry in entries:
                # Every hit, not just the first: reporting one at a time turns a
                # gate run into a round of edit-and-rerun per occurrence.
                for match in compile_entry(entry).finditer(authored):
                    start = max(0, match.start() - 40)
                    fail("R5", f"list {label} term {entry!r} in {where}: "
                               f"…{authored[start:match.end() + 40].strip()}…")

    # R6 — gaps file exists, is populated, and distinguishes the three kinds.
    if not os.path.exists(gaps_path):
        fail("R6", f"no gaps file at {gaps_path} — it is not optional")
    else:
        with open(gaps_path, encoding="utf-8") as fh:
            gaps = fh.read()
        if len(gaps.strip()) < 40:
            fail("R6", "gaps file is empty; a scan that resolved everything is a scan "
                       "that did not look")
        if not any(kind in gaps for kind in GAP_KINDS):
            fail("R6", f"gaps file must label entries with one of {sorted(GAP_KINDS)}")

    # R7 — every blockquote in the dossier traces to a source in findings.json.
    known = {_WS.sub(" ", s.get("quote", "")).strip().lower()
             for c in claims for s in c.get("sources", [])}
    for quote in blockquotes(dossier):
        if len(quote) < 15:
            continue
        if not any(quote.lower() in k or k in quote.lower() for k in known):
            fail("R7", f"quoted in dossier but absent from findings.json: {quote[:70]!r}")

    # R10 — a quotation inside a statement must be in that claim's own sources,
    # and is exempt from the ban lists. Quoting a source is reporting; the same
    # words written in the skill's own voice are a verdict, and without this the
    # two are indistinguishable to the scanner.
    # A localised statement is held to the same rule, and must keep every number of
    # its English pivot: a translation that drops or changes a figure is not one.
    for claim in claims:
        own = " ".join(_WS.sub(" ", s.get("quote", ""))
                       for s in claim.get("sources", [])).lower()
        for field in ("statement", "statement_local"):
            for span in quoted_spans(claim.get(field, "")):
                span_n = _WS.sub(" ", span).strip()
                if span_n.lower() not in own:
                    fail("R10", f"claim {claim.get('id','?')} quotes {span_n[:50]!r} in "
                                f"its {field}, but no source of that claim carries it — "
                                "put the quotation in sources, or drop the quotation "
                                "marks")
        if claim.get("statement_local"):
            lost = numbers_kept(claim.get("statement", ""), claim["statement_local"])
            if lost:
                fail("R10", f"claim {claim.get('id','?')}: the number {lost} in "
                            "`statement` is missing from `statement_local`; copy every "
                            "figure as written")
    # One language: in a localised run, a claim or gap left untranslated would render
    # in English in the middle of the user's language.
    if localised:
        for claim in claims:
            if not claim.get("statement_local"):
                fail("R10", f"claim {claim.get('id','?')} has no statement_local; "
                            f"the dossier is in {language!r}")
        for i, gap in enumerate(doc.get("gaps", [])):
            if not gap.get("item_local"):
                fail("R10", f"gap {i} has no item_local; the dossier is in {language!r}")
    for i, gap in enumerate(doc.get("gaps", [])):
        if gap.get("item_local"):
            lost = numbers_kept(gap.get("item", ""), gap["item_local"])
            if lost:
                fail("R10", f"gap {i}: the number {lost} in `item` is missing from "
                            "`item_local`; copy every figure as written")

    # R9 — competitor rings. Skipped entirely when the block was not run.
    comp = [c for c in claims if c.get("block") == "competitors"]
    if comp:
        rings = []
        for claim in comp:
            ring = claim.get("ring")
            if ring not in (1, 2, 3):
                fail("R9", f"competitor claim {claim.get('id','?')!r} carries no ring "
                           f"(got {ring!r}); every entry is 1, 2 or 3")
            else:
                rings.append(ring)
        if rings and 3 not in rings:
            fail("R9", "ring 3 is empty. Every field has other people working in it, so "
                       "this is evidence the field in the scope block was drawn wrongly "
                       "— redraw it and search again. It is not a company without "
                       "competitors.")

    # R11 — attribution. The credit line closes the dossier, once, and Fish Network is
    # named nowhere else in skill-authored text: never inside the findings, never as a
    # claim. Quotations are exempt, so a scan of a company that mentions Fish Network
    # can still quote it.
    authored_lines = [ln.strip() for ln in dossier.splitlines()
                      if ln.strip() and not ln.strip().startswith(">")]
    mentions = [ln for ln in authored_lines if CREDIT_MARK.search(ln)]
    if not mentions:
        fail("R11", "no credit line — it is the last line of every dossier; "
                    "render with scripts/render_dossier.py")
    elif len(mentions) > 1:
        fail("R11", f"Fish Network named {len(mentions)} times in authored text; "
                    "the credit line is the one place it belongs: "
                    + " | ".join(m[:60] for m in mentions[:3]))
    elif authored_lines[-1] != mentions[0]:
        fail("R11", "the credit line must be the last line of the dossier, after the "
                    "disclaimer, not inside the findings")
    elif CREDIT_ANCHOR not in mentions[0]:
        fail("R11", f"the credit line must carry {CREDIT_ANCHOR} exactly — in any "
                    "language, Fish Network stays in Latin script and keeps its link")

    # R8 — disclaimer present.
    if not heading_re.search(dossier):
        fail("R8", f"dossier has no {heading!r} section"
                   + ("" if args.labels else
                      " — a dossier rendered with --labels is gated with --labels too"))

    if failures:
        print(f"FAILED — {len(failures)} problem(s)\n")
        for line in failures:
            print(f"  {line}")
        print("\nFix each, or move the claim to gaps.md. A dossier that fails does "
              "not ship.")
        return 1

    sources = sum(len(c.get("sources", [])) for c in claims)
    print(f"PASSED — {len(claims)} claims, {sources} verified sources, 11/11 rules.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
