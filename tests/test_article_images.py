"""短文圖片的測試：用暫存資料夾的假筆記和假短文，不碰正式的 content/ 與 public/。"""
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

NOTE = """---
title: 測試筆記
created: 2026-01-01
category: git
---

# 測試筆記

![筆記圖](../../assets/note/圖%201.png)
"""
ARTICLE = """---
title: 測試短文
summary: 測試
date: 2026-01-02
category: ai
---

# 測試短文

{body}
"""


class ArticleImageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.notes, self.articles, self.out = root / "notes-repo", root / "articles", root / "out"
        (self.notes / "notes" / "git").mkdir(parents=True)
        (self.notes / "notes" / "git" / "note.md").write_text(NOTE, encoding="utf-8")
        for rel in ("note/圖 1.png", "article/a.png", "unused/x.png"):
            path = self.notes / "assets" / rel
            path.parent.mkdir(parents=True)
            path.write_bytes(rel.encode("utf-8"))
        (self.notes / "secret.png").write_bytes(b"no")
        self.articles.mkdir()
        # 上一次產生的結果：出錯時要留著，成功時要清掉
        self.out.mkdir()
        (self.out / "old.html").write_text("old", encoding="utf-8")

    def run_build(self, body, notes_pages="full"):
        (self.articles / "demo.md").write_text(ARTICLE.format(body=body), encoding="utf-8")
        with open(os.path.join(build.HERE, "site.yaml"), encoding="utf-8") as fh:
            cfg = build.yaml.safe_load(fh)
        cfg.update(feature="demo", picks=[], checks=[], notes_pages=notes_pages)
        with mock.patch.object(build, "ARTICLES_DIR", str(self.articles)), \
                contextlib.redirect_stdout(io.StringIO()):
            build.Site(cfg, str(self.notes), str(self.out), False).run()
        return (self.out / "articles" / "demo" / "index.html").read_text(encoding="utf-8")

    def test_article_image_is_copied_and_linked(self):
        page = self.run_build("![說明](assets/article/a.png)")
        self.assertIn('src="../../assets/article/a.png"', page)
        self.assertEqual((self.out / "assets/article/a.png").read_bytes(), b"article/a.png")
        self.assertFalse((self.out / "old.html").exists())

    def test_note_image_still_works_and_unused_is_not_copied(self):
        self.run_build("文字")
        self.assertTrue((self.out / "assets/note/圖 1.png").is_file())
        self.assertFalse((self.out / "assets/unused").exists())

    def test_github_mode_keeps_article_image_only(self):
        self.run_build("![說明](assets/article/a.png)", notes_pages="github")
        self.assertTrue((self.out / "assets/article/a.png").is_file())
        self.assertFalse((self.out / "assets/note").exists())

    def test_external_image_is_unchanged(self):
        self.assertIn('src="https://example.com/a.png"', self.run_build("![說明](https://example.com/a.png)"))

    def test_bad_image_stops_and_keeps_old_output(self):
        for src in ("assets/article/missing.png", "secret.png", "assets/../secret.png", "../articles/demo.md"):
            with self.subTest(src=src):
                with self.assertRaisesRegex(SystemExit, "短文的圖片找不到"):
                    self.run_build(f"![說明]({src})")
                self.assertTrue((self.out / "old.html").is_file())


if __name__ == "__main__":
    unittest.main()
