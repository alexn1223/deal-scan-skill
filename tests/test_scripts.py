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


if __name__ == "__main__":
    unittest.main()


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
