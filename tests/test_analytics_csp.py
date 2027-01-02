"""流量統計與 CSP 的測試：每頁放一次統計、沒有行內 script，CSP 只放行那一支。"""
import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

NOTE = "---\ntitle: 測試筆記\ncreated: 2026-01-01\n---\n\n內文\n"
ARTICLE = "---\ntitle: 測試短文\nsummary: 測試\ndate: 2026-01-02\ncategory: ai\n---\n\n內文\n"
BEACON = "https://static.cloudflareinsights.com/beacon.min.js"


class AnalyticsTest(unittest.TestCase):
    def run_build(self, notes_pages):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        notes, articles, out = root / "notes-repo", root / "articles", root / "out"
        (notes / "notes" / "git").mkdir(parents=True)
        (notes / "notes" / "git" / "note.md").write_text(NOTE, encoding="utf-8")
        articles.mkdir()
        (articles / "demo.md").write_text(ARTICLE, encoding="utf-8")
        cfg = build.yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8"))
        cfg.update(feature="demo", picks=[], checks=[], notes_pages=notes_pages)
        with mock.patch.object(build, "ARTICLES_DIR", str(articles)), contextlib.redirect_stdout(io.StringIO()):
            build.Site(cfg, str(notes), str(out), False).run()
        return out, {p.relative_to(out).as_posix(): p.read_text(encoding="utf-8") for p in out.rglob("*.html")}

    def test_every_page_has_beacon_once_and_no_inline_script(self):
        out, pages = self.run_build("full")
        self.assertGreaterEqual(len(pages), 5)
        for url, text in pages.items():
            with self.subTest(url):
                self.assertEqual(text.count(BEACON), 1)
                self.assertEqual(text.count('"spa": false'), 1)
                self.assertEqual(re.findall(r"<script(?![^>]*\bsrc=)", text), [])
        self.assertTrue((out / "filter.js").is_file())
        self.assertIn('src="../filter.js"', pages["articles/index.html"])
        self.assertIn('src="../filter.js"', pages["notes/index.html"])

    def test_redirect_pages_have_no_beacon(self):
        _, pages = self.run_build("github")
        redirects = [t for t in pages.values() if 'http-equiv="refresh"' in t]
        self.assertTrue(redirects)
        self.assertFalse([t for t in redirects if BEACON in t])

    def test_csp_only_allows_own_files_and_beacon(self):
        csp = re.search(r'Content-Security-Policy "([^"]+)"', (ROOT / "Caddyfile").read_text(encoding="utf-8")).group(1)
        rules = {d.split()[0]: d.split()[1:] for d in csp.split(";")}
        self.assertEqual(rules["script-src"], ["'self'", BEACON])
        self.assertEqual(rules["connect-src"], ["'self'", "https://cloudflareinsights.com"])


if __name__ == "__main__":
    unittest.main()
