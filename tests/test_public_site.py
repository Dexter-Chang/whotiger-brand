"""檢查 commit 進去、真正要上線的 public/：每頁都有流量統計，而且不會被 CSP 擋掉。"""
import json
import re
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
BEACON = "https://static.cloudflareinsights.com/beacon.min.js"
# 故意在這裡另寫一份，不從產生器讀：產生器改錯時才測得出來。真的要換設定時，兩邊一起改
SETTINGS = {"token": "aa682f3245f547a0a55950604c930f85", "spa": False}
PUBLIC = ROOT / "public"
SITE_URL = "https://www.whotiger.com/"


class _Scripts(HTMLParser):
    """收集頁面裡的 script 標籤，並記下是不是轉址頁。"""

    def __init__(self) -> None:
        super().__init__()
        self.scripts: list[dict[str, str | None]] = []
        self.redirect = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "script":
            self.scripts.append(values)
        elif tag == "meta" and (values.get("http-equiv") or "").lower() == "refresh":
            self.redirect = True


def read_page(path: Path) -> _Scripts:
    parser = _Scripts()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser


def read_csp() -> dict[str, list[str]]:
    text = (ROOT / "Caddyfile").read_text(encoding="utf-8")
    policy = re.search(r'^\s*Content-Security-Policy "([^"]+)"', text, re.MULTILINE)
    if policy is None:
        raise AssertionError("Caddyfile 沒有 Content-Security-Policy")
    return {rule.split()[0]: rule.split()[1:] for rule in policy.group(1).split(";") if rule.strip()}


class PublicSiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.pages = {p.relative_to(PUBLIC).as_posix(): read_page(p) for p in sorted(PUBLIC.rglob("*.html"))}

    def test_main_pages_exist(self) -> None:
        for name in ("index.html", "articles/index.html", "notes/index.html"):
            self.assertIn(name, self.pages, "public/ 不完整，請重新執行 build.py")

    def test_every_page_has_beacon_once(self) -> None:
        for name, page in self.pages.items():
            beacons = [s for s in page.scripts if s.get("src") == BEACON]
            with self.subTest(name):
                if page.redirect:
                    self.assertEqual(beacons, [], "轉址頁不能放流量統計，會重複計算")
                    continue
                self.assertEqual(len(beacons), 1, "每頁要剛好一份流量統計：看 build.py 的 ANALYTICS，改完要重新產生 public/")
                self.assertEqual(json.loads(beacons[0].get("data-cf-beacon") or "{}"), SETTINGS, "流量統計的設定不對")

    def test_sitemap_lists_every_real_page_once(self) -> None:
        root = ET.parse(PUBLIC / "sitemap.xml").getroot()
        ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        urls = [unquote(loc.text or "") for loc in root.iter(f"{ns}loc")]
        expected = [SITE_URL + name.removesuffix("index.html") for name, page in self.pages.items() if not page.redirect]
        self.assertCountEqual(urls, expected, "sitemap 要剛好列出全部正式頁面，不含轉址頁：請重新執行 build.py")

    def test_other_scripts_are_own_files(self) -> None:
        for name, page in self.pages.items():
            for script in page.scripts:
                src = script.get("src")
                if src == BEACON:
                    continue
                with self.subTest(name, src=src):
                    self.assertTrue(src, "頁面裡直接寫的 script 會被 CSP 擋掉，請放成 static/ 的檔案")
                    base = PUBLIC if src.startswith("/") else (PUBLIC / name).parent
                    self.assertTrue((base / src.lstrip("/")).is_file(), "script 不是這個網站的檔案，會被 CSP 擋掉")

    def test_csp_allows_beacon_only(self) -> None:
        csp = read_csp()
        self.assertEqual(csp.get("script-src"), ["'self'", BEACON], "CSP 要放行流量統計，而且不能多放行別的 script")
        self.assertEqual(csp.get("connect-src"), ["'self'", "https://cloudflareinsights.com"], "CSP 要放行統計的回傳網址")


if __name__ == "__main__":
    unittest.main()
