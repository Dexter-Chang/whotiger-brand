"""首頁開頭的測試：主張、自我介紹和「看起來／實際一測」對照，用暫存資料夾，不碰 public/。"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build  # noqa: E402

NOTE = "---\ntitle: 測試筆記\ncreated: 2026-01-01\n---\n\n內文\n"
ARTICLE = "---\ntitle: 測試短文\nsummary: 測試\ndate: 2026-01-02\ncategory: ai\n---\n\n內文\n"
CHECK = {"looks": "看起來 <正常>", "result": "其實壞了", "article": "demo"}


def site_config():
    with open(os.path.join(build.HERE, "site.yaml"), encoding="utf-8") as fh:
        return build.yaml.safe_load(fh)


class HomeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.notes, self.articles, self.out = root / "notes-repo", root / "articles", root / "out"
        (self.notes / "notes" / "git").mkdir(parents=True)
        (self.notes / "notes" / "git" / "note.md").write_text(NOTE, encoding="utf-8")
        self.articles.mkdir()
        (self.articles / "demo.md").write_text(ARTICLE, encoding="utf-8")
        self.out.mkdir()
        (self.out / "old.html").write_text("old", encoding="utf-8")

    def run_build(self, checks):
        cfg = site_config()
        cfg.update(feature="demo", picks=[], checks=checks)
        with mock.patch.object(build, "ARTICLES_DIR", str(self.articles)), \
                contextlib.redirect_stdout(io.StringIO()):
            build.Site(cfg, str(self.notes), str(self.out), False).run()
        return (self.out / "index.html").read_text(encoding="utf-8")

    def test_avatar_and_claim_come_before_feature(self):
        page = self.run_build([CHECK])
        order = [page.index(s) for s in ('class="avatar"', "<h1>", 'class="checks"', 'id="feature"', 'id="follow"')]
        self.assertEqual(order, sorted(order))
        self.assertEqual(page.count("<h1"), 1)
        self.assertEqual(page.count('id="about"'), 1)

    def test_check_links_to_article_and_is_escaped(self):
        page = self.run_build([CHECK])
        self.assertIn('href="articles/demo/" aria-label="看過程：測試短文"', page)
        self.assertIn("看起來 &lt;正常&gt;", page)

    def test_no_checks_leaves_no_empty_list(self):
        self.assertNotIn('class="checks"', self.run_build([]))

    def test_unknown_article_stops_and_keeps_old_output(self):
        with self.assertRaisesRegex(SystemExit, "checks 找不到短文"):
            self.run_build([{**CHECK, "article": "missing"}])
        self.assertTrue((self.out / "old.html").is_file())

    def test_checks_and_picks_do_not_repeat(self):
        cfg = site_config()
        self.assertFalse({k["article"] for k in cfg["checks"]} & set(cfg["picks"]))


if __name__ == "__main__":
    unittest.main()
