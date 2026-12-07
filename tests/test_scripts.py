"""Checks for the three deal-scan scripts. Standard library only.

    python3 -m unittest discover tests

fetch_verify is exercised against a local HTTP server, so these run offline.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "deal-scan")
SCRIPTS = os.path.join(SKILL, "scripts")
SAMPLES = os.path.join(SKILL, "samples")


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fetch_verify = load("fetch_verify")
fetch_verify.PAUSE = 0
render = load("render_dossier")
validate = load("validate_output")

PAGES = {
    "/": (200, "<html><head><title>Acme</title></head><body>Home of Acme</body></html>"),
    "/about": (200, "<html><body><p>Acme builds   rockets\nfor the moon.</p></body></html>"),
    "/recaptcha": (200, '<html><head><script src="https://www.google.com/recaptcha/api.js">'
                        "</script></head><body>Acme was founded in 2021.</body></html>"),
    "/wall": (200, "<html><body>Just a moment... checking your browser</body></html>"),
    "/forbidden": (403, "<html><body>Forbidden</body></html>"),
    "/curly": (200, "<html><body><p>UMAEF is the Company\u2019s first investor, "
                    "called \u201cthe anchor\u201d.</p></body></html>"),
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        status, body = PAGES.get(self.path, (404, "<html><body>Not here</body></html>"))
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class FetchVerify(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def outcome(self, path, quote):
        src = {"url": self.base + path, "quote": quote}
        return fetch_verify.verify_source(src, {})["outcome"]

    def test_quote_present(self):
        self.assertEqual(self.outcome("/about", "Acme builds rockets for the moon."), "verified")

    def test_quote_absent_is_reported_not_crashed(self):
        # Regression: a missing quote used to raise UnboundLocalError.
        self.assertEqual(self.outcome("/about", "Acme builds submarines"), "quote-not-found")

    def test_captcha_script_does_not_hide_a_present_quote(self):
        self.assertEqual(self.outcome("/recaptcha", "Acme was founded in 2021."), "verified")

    def test_bot_wall_without_quote_is_blocked(self):
        self.assertEqual(self.outcome("/wall", "Acme was founded in 2021."), "blocked")

    def test_403_is_blocked(self):
        self.assertEqual(self.outcome("/forbidden", "anything at all here"), "blocked")

    def test_straight_quote_matches_curly_on_page(self):
        # Regression: a quote copied with ' failed against a page printing \u2019.
        self.assertEqual(self.outcome("/curly", "the Company's first investor"), "verified")
        self.assertEqual(self.outcome("/curly", 'called "the anchor"'), "verified")

    def test_folding_does_not_loosen_words(self):
        self.assertEqual(self.outcome("/curly", "the Company's second investor"),
                         "quote-not-found")

    def test_404_is_not_found(self):
        self.assertEqual(self.outcome("/missing-page", "anything at all here"), "not-found")


def run_script(name, *args):
    return subprocess.run([sys.executable, os.path.join(SCRIPTS, name), *args],
                          capture_output=True, text=True)


class RenderAndGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def rendered(self, sample):
        f = os.path.join(SAMPLES, sample + ".findings.json")
        d = os.path.join(self.tmp, "dossier.md")
        g = os.path.join(self.tmp, "gaps.md")
        r = run_script("render_dossier.py", "--findings", f, "--dossier", d, "--gaps", g)
        self.assertEqual(r.returncode, 0, r.stderr)
        return f, d, g

    def gate(self, f, d, g):
        return run_script("validate_output.py", "--findings", f, "--dossier", d, "--gaps", g)

    def test_every_sample_renders_and_passes(self):
        for name in sorted(os.listdir(SAMPLES)):
            if not name.endswith(".findings.json"):
                continue
            sample = name[: -len(".findings.json")]
            with self.subTest(sample=sample):
                r = self.gate(*self.rendered(sample))
                self.assertEqual(r.returncode, 0, r.stdout)

    def test_committed_samples_pass_as_committed(self):
        for name in sorted(os.listdir(SAMPLES)):
            if not name.endswith(".dossier.md"):
                continue
            sample = name[: -len(".dossier.md")]
            with self.subTest(sample=sample):
                r = self.gate(*(os.path.join(SAMPLES, sample + ext)
                                for ext in (".findings.json", ".dossier.md", ".gaps.md")))
                self.assertEqual(r.returncode, 0, r.stdout)

    def test_multiline_quote_stays_inside_its_blockquote(self):
        f, d, g = self.rendered("occam-industries")
        with open(d, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("“User-agent: * Allow: /”", text)

    def test_credit_is_last_line_once(self):
        _, d, _ = self.rendered("obriy-ai")
        with open(d, encoding="utf-8") as fh:
            lines = [ln for ln in fh.read().splitlines() if ln.strip()]
        self.assertEqual(lines[-1], render.CREDIT)
        self.assertEqual(sum("fishnetwork.co" in ln for ln in lines), 1)

    def test_promo_inside_findings_fails_r11(self):
        f, d, g = self.rendered("obriy-ai")
        with open(d, encoding="utf-8") as fh:
            text = fh.read()
        text = text.replace("## People", "Fish Network can help you run an SPV.\n\n## People")
        with open(d, "w", encoding="utf-8") as fh:
            fh.write(text)
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 1)
        self.assertIn("R11", r.stdout)

    def test_unringed_competitor_fails_r9_and_market_block_passes(self):
        # A category acquisition returned under `competitors` with no ring failed the
        # gate in a live run; the competitors brief now routes such items to `market`.
        src = os.path.join(SAMPLES, "occam-industries.findings.json")
        with open(src, encoding="utf-8") as fh:
            doc = json.load(fh)
        donor = next(c for c in doc["claims"] if c["block"] == "competitors")
        event = dict(donor, id="acq-1")
        event.pop("ring", None)
        for block, code in (("competitors", 1), ("market", 0)):
            with self.subTest(block=block):
                doc2 = dict(doc, claims=doc["claims"] + [dict(event, block=block)])
                f = os.path.join(self.tmp, "f.json")
                with open(f, "w", encoding="utf-8") as fh:
                    json.dump(doc2, fh)
                d = os.path.join(self.tmp, "dossier.md")
                g = os.path.join(self.tmp, "gaps.md")
                run_script("render_dossier.py", "--findings", f, "--dossier", d, "--gaps", g)
                r = self.gate(f, d, g)
                self.assertEqual(r.returncode, code, r.stdout)
                if code:
                    self.assertIn("R9", r.stdout)

    def test_missing_credit_fails_r11(self):
        f, d, g = self.rendered("obriy-ai")
        with open(d, encoding="utf-8") as fh:
            text = fh.read().replace(render.CREDIT, "")
        with open(d, "w", encoding="utf-8") as fh:
            fh.write(text)
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 1)
        self.assertIn("R11", r.stdout)

    def test_ban_list_covers_gaps_file(self):
        f, d, g = self.rendered("obriy-ai")
        with open(g, "a", encoding="utf-8") as fh:
            fh.write("\n**The team is only three people.**\n")
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 1)
        self.assertIn("in gaps", r.stdout)

    def test_every_ban_hit_is_reported(self):
        f, d, g = self.rendered("obriy-ai")
        with open(g, "a", encoding="utf-8") as fh:
            fh.write("\n**Page A lists only two names.**\n\n**Page B lists only one date.**\n")
        r = self.gate(f, d, g)
        self.assertEqual(r.stdout.count("term 'only' in gaps"), 2, r.stdout)

    def test_standard_contractual_clauses_is_a_name_not_a_verdict(self):
        # The EU Standard Contractual Clauses are a legal instrument; a DPA naming
        # them failed R5 in a live run. Bare "standard" stays banned.
        for line, code in (("**The DPA uses the EU Standard Contractual Clauses.**", 0),
                           ("**The DPA uses standard terms.**", 1)):
            with self.subTest(line=line):
                f, d, g = self.rendered("obriy-ai")
                with open(g, "a", encoding="utf-8") as fh:
                    fh.write("\n" + line + "\n")
                r = self.gate(f, d, g)
                self.assertEqual(r.returncode, code, r.stdout)

    def test_quoting_fish_network_is_allowed(self):
        # A scan of a company whose sources mention Fish Network can still quote them.
        f, d, g = self.rendered("obriy-ai")
        with open(f, encoding="utf-8") as fh:
            doc = json.load(fh)
        doc["claims"][0]["sources"][0]["quote"] = "Partnered with Fish Network in 2026"
        f2 = os.path.join(self.tmp, "findings.json")
        with open(f2, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        run_script("render_dossier.py", "--findings", f2, "--dossier", d, "--gaps", g)
        r = self.gate(f2, d, g)
        self.assertNotIn("R11", r.stdout)

    def test_credit_and_scaffold_clear_the_ban_lists(self):
        # The credit sits after the disclaimer, where R5 does not look, so check it here.
        a, b, c = validate.load_ban_list(os.path.join(SKILL, "references", "ban-list.md"))
        for entry in a + b:
            self.assertIsNone(validate.compile_entry(entry).search(render.CREDIT), entry)


class BriefPaths(unittest.TestCase):
    """A researcher has none of the conversation and runs in the user's directory, so
    every file a brief points at must be reachable from the brief alone."""

    def test_brief_paths_are_absolute_via_skill_dir(self):
        import re
        path = os.path.join(SKILL, "references", "agent-briefs.md")
        with open(path, encoding="utf-8") as fh:
            briefs = [line for line in fh if line.startswith(">")]
        for line in briefs:
            for m in re.finditer(r"(\S*)((?:references|scripts|schema)/[\w.-]+)", line):
                with self.subTest(ref=m.group(0)):
                    self.assertTrue(m.group(1).endswith("{skill_dir}/"),
                                    f"brief points at {m.group(0)!r} without {{skill_dir}}")


FIXTURES = os.path.join(ROOT, "tests", "fixtures")
PT_LABELS = os.path.join(FIXTURES, "labels.pt.json")

# Portuguese for every claim and gap of the obriy-ai sample. Numbers are copied as
# written in the English pivot, which rule R10 checks.
PT_STATEMENTS = {
    "c1": "Opera com o nome Obriy AI.",
    "c2": "Ronda pré-seed de $500,000 da N1 Investment Company, noticiada em abril de 2026.",
    "c3": "O investidor nomeado lista a empresa na sua própria página de portefólio.",
    "c4": "Viacheslav Shestakovsky aparece com o título CEO & Co-founder.",
    "c5": "Um piloto publicado com o programa GovTech Lab da Ucrânia e o Ministério da Justiça.",
    "c6": "Estão publicados quatro estudos de caso. Nenhum deles nomeia o cliente.",
    "c7": ("Um relatório de um fornecedor estima o mercado de agentes de apoio ao cliente "
           "com IA em $2.5B em 2024, chegando a $53.3B em 2034."),
}
PT_GAPS = [
    "Nome da entidade jurídica e número de registo EDRPOU",
    "Data de registo do domínio obriy.ai",
    "Títulos dos cofundadores Dmytro Nosach e Andrii Bobrov",
    "Número de funcionários e preços",
]


class Localised(unittest.TestCase):
    """Rendering in the user's language, and the gate on a non-English dossier."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def pt_findings(self, edit=None):
        with open(os.path.join(SAMPLES, "obriy-ai.findings.json"), encoding="utf-8") as fh:
            doc = json.load(fh)
        for c in doc["claims"]:
            c["statement_local"] = PT_STATEMENTS[c["id"]]
        for g, item in zip(doc["gaps"], PT_GAPS):
            g["item_local"] = item
        if edit:
            edit(doc)
        f = os.path.join(self.tmp, "findings.json")
        with open(f, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False)
        return f

    def render(self, f, labels=PT_LABELS):
        d = os.path.join(self.tmp, "dossier.md")
        g = os.path.join(self.tmp, "gaps.md")
        args = ["--findings", f, "--dossier", d, "--gaps", g]
        if labels:
            args += ["--labels", labels]
        r = run_script("render_dossier.py", *args)
        return r, d, g

    def gate(self, f, d, g, labels=PT_LABELS):
        args = ["--findings", f, "--dossier", d, "--gaps", g]
        if labels:
            args += ["--labels", labels]
        return run_script("validate_output.py", *args)

    def read(self, path):
        with open(path, encoding="utf-8") as fh:
            return fh.read()

    def write_labels(self, **changes):
        with open(PT_LABELS, encoding="utf-8") as fh:
            lab = json.load(fh)
        lab.update(changes)
        path = os.path.join(self.tmp, "labels.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(lab, fh, ensure_ascii=False)
        return path

    # -- English output does not move -------------------------------------------------

    def test_no_labels_is_byte_identical_to_committed_samples(self):
        for name in sorted(os.listdir(SAMPLES)):
            if not name.endswith(".findings.json"):
                continue
            sample = name[: -len(".findings.json")]
            with self.subTest(sample=sample):
                d = os.path.join(self.tmp, sample + ".dossier.md")
                g = os.path.join(self.tmp, sample + ".gaps.md")
                r = run_script("render_dossier.py", "--findings",
                               os.path.join(SAMPLES, name), "--dossier", d, "--gaps", g)
                self.assertEqual(r.returncode, 0, r.stderr)
                for ext, path in ((".dossier.md", d), (".gaps.md", g)):
                    with open(os.path.join(SAMPLES, sample + ext), "rb") as a, \
                            open(path, "rb") as b:
                        self.assertEqual(a.read(), b.read(), sample + ext)

    def test_english_labels_template_matches_builtin_table(self):
        # references/labels.en.json is what the orchestrator translates; it must hold
        # every key of the built-in table, with the same values.
        path = os.path.join(SKILL, "references", "labels.en.json")
        with open(path, encoding="utf-8") as fh:
            lab = json.load(fh)
        self.assertEqual(set(lab), set(render.LABELS))
        for key, value in render.LABELS.items():
            if key != "disclaimer":
                self.assertEqual(lab[key], value, key)
        with open(os.path.join(SKILL, "references", "disclaimer.md"), encoding="utf-8") as fh:
            self.assertEqual(lab["disclaimer"], fh.read().strip())
        r, d, g = self.render(os.path.join(SAMPLES, "obriy-ai.findings.json"), path)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.read(d).replace("`gaps.md`", "`obriy-ai.gaps.md`"),
                         self.read(os.path.join(SAMPLES, "obriy-ai.dossier.md")))

    # -- Portuguese render ------------------------------------------------------------

    def test_portuguese_render_is_portuguese_and_passes(self):
        f = self.pt_findings()
        r, d, g = self.render(f)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr, "")
        text, gaps = self.read(d), self.read(g)
        for english in ("## At a glance", "How to read this", "## Disclaimer",
                        "Made with deal-scan", "Trades as Obriy AI", "Identity and filings",
                        "date not recorded", "Ring 1", "fetches`", "`started "):
            self.assertNotIn(english, text)
        for pt in ("## Visão geral", "## Aviso legal", "Opera com o nome Obriy AI.",
                   "Como ler este documento", "## Identidade e registos"):
            self.assertIn(pt, text)
        self.assertIn("## não encontrado `not-found`", gaps)
        self.assertIn("**Data de registo do domínio obriy.ai**", gaps)
        self.assertNotIn("Domain registration date", gaps)
        lines = [ln for ln in text.splitlines() if ln.strip()]
        with open(PT_LABELS, encoding="utf-8") as fh:
            self.assertEqual(lines[-1], json.load(fh)["credit"])
        # Quotations stay verbatim, in their own language.
        self.assertIn("> “", text)
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("11/11", r.stdout)

    def test_portuguese_dossier_gated_without_labels_fails_r8(self):
        f = self.pt_findings()
        _, d, g = self.render(f)
        r = self.gate(f, d, g, labels=None)
        self.assertEqual(r.returncode, 1)
        self.assertIn("R8", r.stdout)

    def test_arabic_credit_and_heading_pass_r8_and_r11(self):
        labels = self.write_labels(
            language="ar", disclaimer_heading="إخلاء المسؤولية",
            credit=("*صُنع باستخدام deal-scan، وهي مهارة بحث مجانية من "
                    "[Fish Network](https://fishnetwork.co) — بنية تحتية قابلة للتخصيص "
                    "للاستثمار في الأصول الخاصة.*"))
        f = self.pt_findings()
        r, d, g = self.render(f, labels)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.gate(f, d, g, labels)
        self.assertEqual(r.returncode, 0, r.stdout)

    # -- the no-verdict rule holds in another language -------------------------------

    def test_verdict_in_english_pivot_is_caught(self):
        # The reader never sees `statement`, but the gate still reads it.
        def edit(doc):
            doc["claims"][5]["statement"] = ("Only four case studies are published. "
                                             "None of them names the client.")
        f = self.pt_findings(edit)
        _, d, g = self.render(f)
        self.assertNotIn("Only four", self.read(d))
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 1)
        self.assertIn("term 'only' in findings.json claim c6 (English pivot)", r.stdout)

    def test_verdict_in_english_gap_pivot_is_caught(self):
        def edit(doc):
            doc["gaps"][3]["item"] = "Headcount and pricing, which raises questions"
        f = self.pt_findings(edit)
        _, d, g = self.render(f)
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 1)
        self.assertIn("raises questions", r.stdout)

    def test_untranslated_verdict_in_local_text_is_caught(self):
        def edit(doc):
            doc["claims"][0]["statement_local"] = "Opera com o nome Obriy AI, o leader do setor."
        f = self.pt_findings(edit)
        _, d, g = self.render(f)
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 1)
        self.assertIn("term 'leader' in dossier", r.stdout)

    def test_pivot_must_be_english(self):
        # A pivot in the local language's own script leaves the English lists blind.
        def edit(doc):
            doc["claims"][0]["statement"] = "Работает под названием Обрий."
            doc["claims"][0]["statement_local"] = "Работает под названием Обрий."
        f = self.pt_findings(edit)
        _, d, g = self.render(f)
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 1)
        self.assertIn("claim c1 has local text but no English pivot", r.stdout)

    def test_translation_must_keep_every_number(self):
        def edit(doc):
            doc["claims"][6]["statement_local"] = (
                "Um relatório estima o mercado em $2.5B em 2024, chegando a $80B em 2034.")
        f = self.pt_findings(edit)
        _, d, g = self.render(f)
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 1)
        self.assertIn("claim c7: the number 53", r.stdout)

    def test_untranslated_claim_fails_in_a_localised_run(self):
        def edit(doc):
            del doc["claims"][3]["statement_local"]
            del doc["gaps"][0]["item_local"]
        f = self.pt_findings(edit)
        r, d, g = self.render(f)
        self.assertIn("render in English", r.stderr)
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 1)
        self.assertIn("claim c4 has no statement_local", r.stdout)
        self.assertIn("gap 0 has no item_local", r.stdout)

    def test_number_formats_and_scripts_compare_equal(self):
        self.assertIsNone(validate.numbers_kept("$1,200.5 in 2024", "1.200,5 $ em 2024"))
        self.assertIsNone(validate.numbers_kept("raised $40M in 2021", "جمعت ٤٠ مليون دولار في ٢٠٢١"))
        self.assertEqual(validate.numbers_kept("3 roles", "três vagas"), "3")

    def test_quotation_in_local_statement_must_trace_to_sources(self):
        def edit(doc):
            doc["claims"][0]["statement_local"] = "A empresa diz ser «a melhor plataforma do país»."
        f = self.pt_findings(edit)
        _, d, g = self.render(f)
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 1)
        self.assertIn("in its statement_local", r.stdout)

    def test_fish_network_inside_local_text_fails_r11(self):
        def edit(doc):
            doc["claims"][2]["statement_local"] += " A Fish Network ajuda a montar um SPV."
        f = self.pt_findings(edit)
        _, d, g = self.render(f)
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 1)
        self.assertIn("R11", r.stdout)

    # -- the labels file is complete or refused --------------------------------------

    def test_credit_without_latin_name_and_link_is_refused(self):
        for credit in ("*Feito com deal-scan, da Fish Network.*",
                       "*صُنع بواسطة [فيش نتورك](https://fishnetwork.co)*"):
            with self.subTest(credit=credit):
                r, _, _ = self.render(self.pt_findings(), self.write_labels(credit=credit))
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("Latin script", r.stderr)

    def test_gate_rejects_credit_without_link(self):
        f = self.pt_findings()
        _, d, g = self.render(f)
        text = self.read(d).replace("[Fish Network](https://fishnetwork.co)", "Fish Network")
        with open(d, "w", encoding="utf-8") as fh:
            fh.write(text)
        r = self.gate(f, d, g)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Latin script", r.stdout)

    def test_labels_with_missing_key_or_wrong_fields_are_refused(self):
        with open(PT_LABELS, encoding="utf-8") as fh:
            lab = json.load(fh)
        del lab["at_a_glance"]
        path = os.path.join(self.tmp, "short.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(lab, fh)
        r, _, _ = self.render(self.pt_findings(), path)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("missing keys: at_a_glance", r.stderr)
        r, _, _ = self.render(self.pt_findings(), self.write_labels(header="Pesquisa · {date}"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("header must use the fields", r.stderr)

    def test_portuguese_labels_clear_the_ban_lists(self):
        a, b, c = validate.load_ban_list(os.path.join(SKILL, "references", "ban-list.md"))
        with open(PT_LABELS, encoding="utf-8") as fh:
            lab = json.load(fh)
        text = json.dumps({k: v for k, v in lab.items() if k != "disclaimer"},
                          ensure_ascii=False)
        for entry in a + b:
            self.assertIsNone(validate.compile_entry(entry).search(text), entry)


if __name__ == "__main__":
    unittest.main()
