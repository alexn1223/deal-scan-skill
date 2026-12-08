# deal-scan

**A free due-diligence research bot for Claude.** Name a startup and get back a research
brief built from public sources, with a link on every line. It does not give opinions:
no scores, no verdicts, no "invest / pass". It shows you what the sources say, where they
disagree, and what it could not find.

Made by [Fish Network](https://fishnetwork.co) — customisable private asset investment
infrastructure.

| Skill | What you get | Runs on |
|---|---|---|
| `deal-scan-lite` | A quick brief: who the team is, what the company does, how big the field is, whether it has raised, and who else works in it. A link on every line. About 15 minutes, no setup. | claude.ai, Claude Desktop, Claude Code |
| `deal-scan` | The full dossier: four researchers work in parallel, every quotation is checked against the live page by a script, and the result passes an eleven-rule gate before you see it. | Claude Code |

## What you get, in 30 seconds

From a real run of `deal-scan` on Resend, 7 December 2026 (full output in
[`skills/deal-scan/samples/resend.dossier.md`](skills/deal-scan/samples/resend.dossier.md)):

**Deal scan: Resend** · 7 Dec 2026 · 108 findings · 275 sources, every quotation checked against the live page

| Section | Findings | Sources |
|---|---:|---:|
| Operating scope | 2 | 5 |
| Identity and filings | 9 | 12 |
| Funding history | 10 | 24 |
| People | 26 | 86 |
| Product and traction | 22 | 53 |
| Market | 9 | 19 |
| Competitors (ring 1: 8 · ring 2: 8 · ring 3: 5) | 21 | 65 |
| Digital footprint | 9 | 11 |

**Where sources disagree:** 14 findings · **Looked for and not resolved:** 39 items (12 blocked, 8 not-checkable, 19 not-found)

A finding, as it appears in the dossier:

**Resend announced an $18M Series A led by Andreessen Horowitz; a16z's own post dated 4 Dec 2024 states it led the Series A and joined the board.**  
`primary-third` · `primary-self`

> “Resend just raised an $18M Series A led by Andreessen Horowitz.” — [resend.com](https://resend.com/blog/series-a)
>
> “We are excited to lead their series A and join the board of Resend.” — [a16z.com](https://a16z.com/announcement/investing-in-resend/)

And one where the sources disagree, shown side by side and left unresolved:

**The seed round date differs by source: Resend's handbook and Sacra date it April 2023; the Resend blog post and TechCrunch article are dated July 2023.**  
`primary-self` · `aggregator`

> “Apr 2023: $3m seed round” — [resend.com](https://resend.com/handbook/company/how-we-got-here)
>
> “raised a $3 million seed round in April 2023, announced in July” — [sacra.com](https://sacra.com/c/resend/)

Every finding is a statement, the exact words of its source, and a link. The tag says
what kind of source it is: `primary-self` means the company said it (which shows it was
said, not that it is true), `primary-third` means a counterparty such as an investor or
customer said it, `registry` means an official body recorded it.

## Install

### Claude Code

    /plugin marketplace add Fish-Network/deal-scan-skill
    /plugin install deal-scan@deal-scan-skill

Both skills install together. Then:

    use deal-scan on resend.com
    use deal-scan-lite on mintlify.com

### claude.ai or Claude Desktop

Use `deal-scan-lite` (the full `deal-scan` needs Claude Code, because it runs subagents
and Python scripts). Download `deal-scan-lite.zip` from the
[latest release](https://github.com/Fish-Network/deal-scan-skill/releases/latest), or build it:

    git clone https://github.com/Fish-Network/deal-scan-skill
    cd deal-scan-skill/skills
    zip -qr deal-scan-lite.zip deal-scan-lite -x '*.DS_Store'

Then upload `deal-scan-lite.zip` in **Settings → Capabilities → Skills** (code execution
must be on), and ask: `use deal-scan-lite on <company>`.

## How a run goes

1. **Scope.** The skill reads the company's own site and tells you the field it thinks the
   company is in and the countries its customers are in. Correct either one — a wrong
   field sends the competitor search in the wrong direction.
2. **Research.** `deal-scan-lite` works through four questions in one pass. `deal-scan`
   sends four researchers at once: company and filings, people, product and market, and
   competitors (in three rings: doing the same thing, chasing the same customer, working
   in the same field — including a search in the local language of each country).
3. **Output.** `deal-scan` writes three files to `deal-scan/<company>/`:

       dossier.md     the readable document, with an "At a glance" summary at the top
       findings.json  the same content structured, one record per claim
       gaps.md        what could not be found, and where it was looked for

Afterwards, name an area to go deeper: `more on competitors`, `more on the founders`.

## What it will not do

It will not tell you whether to invest, whether the team is strong, whether the valuation
is fair, or whether anything is a red flag. Ask, and it says it has no basis for an
opinion and offers to find more sources instead.

This is desk research from public sources at one moment in time. It is not legal due
diligence, not an audit, not a background check, and not investment advice.

## How the full version decides what may ship

Three standard-library Python scripts sit between the model and the output. No
dependencies.

- `fetch_verify.py` re-fetches every cited URL and checks the quoted words are actually
  on the page. It probes each site with a random path first, because many sites answer
  "200 OK" for pages that do not exist. It separates `blocked` (bot wall, paywall, login)
  from `not-found`, because a page you could not reach is not missing information.
- `render_dossier.py` writes the dossier from `findings.json`, so the readable document
  can never say something the structured record does not.
- `validate_output.py` is the gate. Eleven rules: every claim sourced, every source
  classed, timestamped and verified, no verdict or hedge words in the skill's own text
  (quotations are exempt — a source may say anything), a populated gaps file, every
  quotation traceable, the disclaimer present, competitor rings well formed, and the
  credit line in its one place. A run that fails does not ship.

Bundled samples, each with its verification results recorded:

    python3 skills/deal-scan/scripts/validate_output.py \
        --findings skills/deal-scan/samples/resend.findings.json \
        --dossier  skills/deal-scan/samples/resend.dossier.md \
        --gaps     skills/deal-scan/samples/resend.gaps.md

Samples are snapshots: pages change, so re-running `fetch_verify.py` on an old sample will
report some quotes as no longer found. That is the check working.

Tests (offline, standard library):

    python3 -m unittest discover tests

## Any language

Ask in Portuguese, Arabic, Japanese or any other language and the whole answer comes back
in that language: headings, findings, gaps, disclaimer. Quotations stay in the words of
the source, with a translation after them. In the full version the gate still checks the
English text behind every translated line, so the no-verdict rules hold in every language.

## Privacy

deal-scan collects nothing. It runs inside your own Claude session: research goes from
your Claude to the public web pages it cites, and the scripts write files only to your
own folder. Nothing is sent to Fish Network or anyone else, and there is no tracking or
analytics.

## About

deal-scan is a free skill from [Fish Network](https://fishnetwork.co). Each brief and
dossier ends with a one-line credit. If you tell it you are running a fund, syndicate or
SPV, it may add one sentence about what Fish Network builds — once, after the research,
never inside it. Ask it not to and it won't. The credit is not sponsored content, and no
company in a brief has paid or been asked to appear.

## License

MIT. See [LICENSE](LICENSE).
