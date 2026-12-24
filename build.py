#!/usr/bin/env python3
"""WhoTiger 品牌頁產生器。

從 tiger-notes-public 的 Markdown 產生：
  public/index.html                       首頁（最新筆記自動列出）
  public/notes/index.html                 全部筆記列表（可按分類切換）
  public/notes/<分類>/<檔名>/index.html    每篇筆記的文章頁
  public/assets/...                       筆記用到的圖片

用法：
  python build.py --notes 路徑/到/tiger-notes-public --out public
  加 --explicit-index 會把資料夾連結寫成 .../index.html（給本機直接開檔或預覽用）

輸出不含建置時間，內容沒變時重跑會得到一模一樣的檔案，排程才不會每天多一個沒意義的 commit。
"""
import argparse
import html
import os
import re
import shutil
import sys
import urllib.parse

import nh3
import yaml
from markdown_it import MarkdownIt

HERE = os.path.dirname(os.path.abspath(__file__))
esc = html.escape
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
         '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
         '<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@500;700;900'
         '&amp;family=Noto+Sans+TC:wght@400;500;700&amp;display=swap" rel="stylesheet">')

ALLOWED_TAGS = {
    "a", "p", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6", "strong", "em", "del", "s",
    "code", "pre", "blockquote", "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td",
    "img", "sub", "sup", "kbd", "details", "summary",
}
ALLOWED_ATTRS = {
    "a": {"href", "title"}, "img": {"src", "alt", "title"}, "code": {"class"},
    "th": {"style"}, "td": {"style"}, "ol": {"start"},
}


class Site:
    def __init__(self, cfg, notes_dir, out_dir, explicit_index):
        self.cfg = cfg
        self.notes_dir = os.path.abspath(notes_dir)
        self.out = os.path.abspath(out_dir)
        self.explicit = explicit_index
        self.cats = cfg.get("categories", {})
        self.notes = []
        self.by_src = {}
        self.problems = []
        self.md = MarkdownIt("commonmark", {"html": True}).enable("table").enable("strikethrough")

    # ---------- 讀取 ----------
    def load(self):
        root = os.path.join(self.notes_dir, "notes")
        for d, _, files in sorted(os.walk(root)):
            for f in sorted(files):
                if not f.endswith(".md"):
                    continue
                src = os.path.join(d, f)
                text = open(src, encoding="utf-8").read()
                m = re.match(r"---\n(.*?)\n---\n", text, re.S)
                if not m:
                    self.problems.append(f"沒有開頭欄位，略過：{os.path.relpath(src, self.notes_dir)}")
                    continue
                fm = yaml.safe_load(m.group(1)) or {}
                body = text[m.end():]
                cat = os.path.basename(d)
                stem = f[:-3]
                note = {
                    "src": src,
                    "rel_src": os.path.relpath(src, self.notes_dir).replace(os.sep, "/"),
                    "cat": cat,
                    "stem": stem,
                    "url": f"notes/{cat}/{stem}/",
                    "title": str(fm.get("title") or stem),
                    "tags": [str(t) for t in (fm.get("tags") or [])],
                    "created": str(fm.get("created") or ""),
                    "updated": str(fm.get("updated") or fm.get("created") or ""),
                    "body": body,
                }
                note["summary"], note["body"] = self.split_summary(body)
                self.notes.append(note)
                self.by_src[os.path.normpath(src)] = note
        # 最新的在前：建立日期，其次更新日期，最後標題
        self.notes.sort(key=lambda n: (n["created"], n["updated"], n["title"]), reverse=True)

    @staticmethod
    def split_summary(body):
        """拿掉文章開頭的 H1、一句話摘要和標籤列（這三樣在頁面上另外顯示）。"""
        lines = body.split("\n")
        out, summary, i = [], "", 0
        while i < len(lines) and not lines[i].strip():
            i += 1
        if i < len(lines) and lines[i].startswith("# "):
            i += 1
        rest = lines[i:]
        for j, line in enumerate(rest):
            s = line.strip()
            if not summary and s.startswith(">") and "一句話摘要" in s:
                summary = re.sub(r"^>\s*\*\*一句話摘要[：:]\*\*\s*", "", s)
                continue
            if summary and re.fullmatch(r"(`#[^`]+`\s*)+", s or "x"):
                continue
            out.append(line)
        return summary, "\n".join(out).strip() + "\n"

    # ---------- 網址 ----------
    def href(self, from_url, to_url):
        """站內相對連結。from_url / to_url 都是站內路徑，例如 notes/ai/x/ 或 index.html。"""
        if self.explicit and (to_url == "" or to_url.endswith("/")):
            to_url = to_url + "index.html"
        depth = from_url.count("/")
        rel = "../" * depth + to_url
        return urllib.parse.quote(rel, safe="/#.-_~") or "./"

    def gh_url(self, rel_path):
        base = self.cfg.get("notes_repo", "").rstrip("/")
        return f"{base}/blob/main/" + urllib.parse.quote(rel_path)

    # ---------- Markdown ----------
    def render_body(self, note):
        tokens = self.md.parse(cjk_bold(note["body"]))
        src_dir = os.path.dirname(note["src"])
        for tok in tokens:
            for t in (tok.children or []):
                if t.type == "link_open":
                    t.attrSet("href", self.fix_link(note, src_dir, t.attrGet("href") or ""))
                elif t.type == "image":
                    t.attrSet("src", self.fix_image(note, src_dir, t.attrGet("src") or ""))
        raw = self.md.renderer.render(tokens, self.md.options, {})
        clean = nh3.clean(raw, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS,
                          url_schemes={"http", "https", "mailto"}, link_rel="noopener")
        return clean.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")

    def fix_link(self, note, src_dir, href):
        if not href or re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I) or href.startswith("#"):
            return href
        path, _, frag = urllib.parse.unquote(href).partition("#")
        target = os.path.normpath(os.path.join(src_dir, path))
        if target in self.by_src:
            return self.href(note["url"], self.by_src[target]["url"])
        if os.path.exists(target) and target.startswith(self.notes_dir + os.sep):
            return self.gh_url(os.path.relpath(target, self.notes_dir).replace(os.sep, "/"))
        self.problems.append(f"連結找不到目標：{note['rel_src']} → {href}")
        return self.gh_url(note["rel_src"])

    def fix_image(self, note, src_dir, src):
        if not src or re.match(r"^(https?|data):", src, re.I):
            return src
        target = os.path.normpath(os.path.join(src_dir, urllib.parse.unquote(src)))
        assets = os.path.join(self.notes_dir, "assets")
        if target.startswith(assets + os.sep) and os.path.isfile(target):
            rel = os.path.relpath(target, self.notes_dir).replace(os.sep, "/")
            dest = os.path.join(self.out, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copyfile(target, dest)
            return self.href(note["url"], rel)
        self.problems.append(f"圖片找不到：{note['rel_src']} → {src}")
        return ""

    # ---------- 版面 ----------
    def page(self, url, title, desc, main, current, small=True):
        s = self.cfg["site"]
        h = lambda to: self.href(url, to)
        navs = [("本期主題", "#feature" if url == "index.html" else h("index.html") + "#feature", None),
                ("最新筆記", "#latest" if url == "index.html" else h("index.html") + "#latest", None),
                ("全部筆記", h("notes/"), "notes"),
                ("追蹤", "#follow" if url == "index.html" else h("index.html") + "#follow", None),
                ("關於作者", "#about" if url == "index.html" else h("index.html") + "#about", None)]
        nav = "\n".join(f'<a href="{esc(link)}"{" aria-current=\"page\"" if key and key == current else ""}>{label}</a>'
                        for label, link, key in navs)
        home = "#main" if url == "index.html" else h("index.html")
        return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{FONTS}
<link rel="stylesheet" href="{esc(h('style.css'))}">
</head>
<body>
<a class="skip" href="#main">跳到主要內容</a>
<header class="wrap{' small' if small else ''}">
<div class="mast">
<div><a class="name" href="{esc(home)}">{esc(s['name'])}</a>
<div class="sub">{esc(s['tagline'])}</div></div>
</div>
<nav aria-label="主選單">
{nav}
</nav>
</header>
<main id="main" class="wrap">
{main}
</main>
<footer>{esc(s['footer'])}</footer>
</body>
</html>
"""

    def card(self, from_url, n):
        cat = self.cats.get(n["cat"], n["cat"])
        return (f'<article class="card" data-cat="{esc(n["cat"])}"><div class="m">{esc(cat)}・{esc(n["created"])}</div>'
                f'<h3><a href="{esc(self.href(from_url, n["url"]))}">{esc(n["title"])}</a></h3>'
                f'<p>{esc(plain(n["summary"]))}</p></article>')

    def build_home(self):
        c, url = self.cfg, "index.html"
        f = c["feature"]
        latest = "\n".join(self.card(url, n) for n in self.notes[: int(c.get("latest_count", 6))])
        picks = "\n".join(f'<li><div class="m">{esc(p["cat"])}・{esc(str(p["date"]))}</div>'
                          f'<a href="{esc(p["url"])}">{esc(p["title"])}</a></li>' for p in c.get("picks", []))
        social = "\n".join(
            f'<div class="ch"><div class="t">{esc(s["kind"])}</div><div class="h">'
            + (f'<a href="{esc(s["url"])}">{esc(s["name"])}</a>' if s.get("url") else esc(s["name"]))
            + f'</div><p>{esc(s["handle"])}</p></div>' for s in c.get("social", []))
        wl = c.get("work_link") or {}
        main = f"""<section id="feature">
<div class="text">
<div class="kicker">{esc(f['kicker'])}</div>
<h1><a href="{esc(f['url'])}">{esc(f['title'])}</a></h1>
<p>{esc(f['summary'])}</p>
<a class="more" href="{esc(f['url'])}">讀全文</a>
</div>
<div class="art">{FEATURE_SVG}</div>
</section>

<section id="latest">
<h2>最新筆記</h2>
<p class="lead">邊學邊做時整理的筆記，會隨著我新增筆記自動更新。</p>
<div class="grid">
{latest}
</div>
<div class="links"><a href="{esc(self.href(url, 'notes/'))}">看全部 {len(self.notes)} 篇筆記</a></div>
</section>

<section id="picks">
<h2>{esc(c.get('picks_title', '精選短文'))}</h2>
<p class="lead">{esc(c.get('picks_note', ''))}</p>
<ul class="picks">
{picks}
</ul>
</section>

<section id="follow">
<h2>在別的地方找到我</h2>
<div class="row">
{social}
</div>
</section>

<section id="about" class="last">
<div class="mono" aria-hidden="true">虎</div>
<div class="text">
<h2>關於作者</h2>
<p>{esc(c['about'])}</p>
{f'<p class="work">想一起做事？<a href="{esc(wl["url"])}">{esc(wl["text"])}</a></p>' if wl else ''}
</div>
</section>"""
        s = c["site"]
        self.write(url, self.page(url, f"{s['name']}｜{s['tagline']}", s["description"], main, "home", small=False))

    def build_list(self):
        url = "notes/index.html"
        counts = {}
        for n in self.notes:
            counts[n["cat"]] = counts.get(n["cat"], 0) + 1
        order = [k for k in self.cats if k in counts] + sorted(k for k in counts if k not in self.cats)
        buttons = [f'<button type="button" data-f="" aria-pressed="true">全部（{len(self.notes)}）</button>']
        buttons += [f'<button type="button" data-f="{esc(k)}" aria-pressed="false">{esc(self.cats.get(k, k))}（{counts[k]}）</button>'
                    for k in order]
        cards = "\n".join(self.card(url, n) for n in self.notes)
        main = f"""<section class="last">
<div class="crumb"><a href="{esc(self.href(url, 'index.html'))}">首頁</a>・全部筆記</div>
<h2 style="margin-top:12px">全部筆記</h2>
<p class="lead">共 {len(self.notes)} 篇，依建立日期排列，最新的在前。原始檔放在 <a href="{esc(self.cfg.get('notes_repo', ''))}">GitHub</a>。</p>
<div class="filters" role="group" aria-label="依分類切換">
{chr(10).join(buttons)}
</div>
<p class="count" id="count" aria-live="polite">顯示全部 {len(self.notes)} 篇</p>
<div class="grid" id="list">
{cards}
</div>
</section>
<script>
{{
const bs=[...document.querySelectorAll('.filters button')],cs=[...document.querySelectorAll('#list .card')],out=document.getElementById('count');
function show(f){{let n=0;for(const c of cs){{const on=!f||c.dataset.cat===f;c.hidden=!on;if(on)n++}}
for(const b of bs)b.setAttribute('aria-pressed',String(b.dataset.f===f));
out.textContent=f?'顯示 '+n+' 篇':'顯示全部 '+n+' 篇'}}
for(const b of bs)b.addEventListener('click',()=>{{show(b.dataset.f);history.replaceState(null,'',b.dataset.f?'#'+b.dataset.f:location.pathname)}});
const h=decodeURIComponent(location.hash.slice(1));if(bs.some(b=>b.dataset.f===h))show(h);
}}
</script>"""
        s = self.cfg["site"]
        self.write(url, self.page(url, f"全部筆記｜{s['name']}", f"{s['name']} 的全部學習筆記，可按分類切換。", main, "notes"))

    def build_note(self, n):
        url = n["url"] + "index.html"
        cat = self.cats.get(n["cat"], n["cat"])
        body = self.render_body(n)
        dates = f"建立 {esc(n['created'])}" + (f"・更新 {esc(n['updated'])}" if n["updated"] and n["updated"] != n["created"] else "")
        tags = "".join(f"<span>#{esc(t)}</span>" for t in n["tags"])
        summary = nh3.clean(self.md.renderInline(cjk_bold(n["summary"])), tags={"strong", "em", "code", "a"},
                            attributes={"a": {"href"}}, link_rel="noopener") if n["summary"] else ""
        list_url = self.href(url, "notes/")
        main = f"""<div class="post">
<div class="crumb"><a href="{esc(self.href(url, 'index.html'))}">首頁</a>・<a href="{esc(list_url)}">全部筆記</a>・<a href="{esc(list_url)}#{esc(n['cat'])}">{esc(cat)}</a></div>
<h1>{esc(n['title'])}</h1>
<div class="meta">{esc(cat)}・{dates}</div>
{f'<div class="tags">{tags}</div>' if tags else ''}
{f'<div class="summary">{summary}</div>' if summary else ''}
<div class="body">
{body}
</div>
<div class="source"><a href="{esc(list_url)}">看全部筆記</a><a href="{esc(self.gh_url(n['rel_src']))}">在 GitHub 看原始檔</a></div>
</div>"""
        s = self.cfg["site"]
        self.write(url, self.page(url, f"{n['title']}｜{s['name']}", plain(n["summary"])[:160] or n["title"], main, "notes"))

    def write(self, url, text):
        path = os.path.join(self.out, *url.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)

    def run(self):
        if os.path.isdir(self.out):
            shutil.rmtree(self.out)
        os.makedirs(self.out)
        self.load()
        if not self.notes:
            sys.exit("找不到任何筆記，停止（避免把網站清空）。")
        shutil.copyfile(os.path.join(HERE, "static", "style.css"), os.path.join(self.out, "style.css"))
        for n in self.notes:
            self.build_note(n)
        self.build_list()
        self.build_home()
        print(f"完成：{len(self.notes)} 篇筆記 → {self.out}")
        for p in self.problems:
            print("注意：" + p)


def cjk_bold(text):
    """轉換前先處理兩件事（程式碼區塊和行內程式碼不動）：
    1. CommonMark 遇到「**粗體（括號）**接中文」這種寫法會認不出粗體，先換成 <strong>。
    2. 文字裡像 <project> 的佔位寫法會被當成 HTML 而消失，先改成顯示原樣。"""
    parts = re.split(r"(^[ \t>]*(?:```|~~~).*?^[ \t>]*(?:```|~~~)[^\n]*$)", text, flags=re.S | re.M)
    for i in range(0, len(parts), 2):
        lines = parts[i].split("\n")
        for j, line in enumerate(lines):
            if ("**" not in line and "<" not in line) or line.startswith("    "):
                continue
            codes = []
            masked = re.sub(r"(`+)(.+?)\1", lambda m: codes.append(m.group(0)) or f"\x00{len(codes) - 1}\x00", line)
            # 文字裡的 <project>、<nas-ip> 這類佔位寫法不是 HTML，改成顯示原樣
            masked = re.sub(r"<(/?)([A-Za-z][^\s<>/]*)([^<>\n]*)>",
                            lambda m: m.group(0) if (m.group(2).lower() in ALLOWED_TAGS or ":" in m.group(2))
                            else "&lt;" + m.group(0)[1:-1] + "&gt;", masked)
            masked = re.sub(r"\*\*([^*\n]+?)\*\*", r"<strong>\1</strong>", masked)
            lines[j] = re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], masked)
        parts[i] = "\n".join(lines)
    return "".join(parts)


def plain(md_text):
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md_text)
    t = re.sub(r"[*_`]", "", t)
    return t.strip()


FEATURE_SVG = """<svg viewBox="0 0 400 300" role="img" aria-label="流程圖：表單送出，AI 分類寫回試算表，再寄出確認信">
<rect class="box" x="16" y="40" width="112" height="140"/><text x="38" y="72">表單</text>
<line class="ln" x1="36" y1="98" x2="108" y2="98"/><line class="ln" x1="36" y1="120" x2="96" y2="120"/>
<rect class="hot" x="36" y="146" width="72" height="22"/><text class="on" x="54" y="163">送出</text>
<path class="line" d="M128 110 H160"/><path class="line" d="M152 102 L160 110 L152 118"/>
<rect class="box" x="164" y="24" width="120" height="172"/><text x="180" y="56">試算表</text>
<line class="ln" x1="180" y1="82" x2="268" y2="82"/><line class="ln" x1="180" y1="106" x2="268" y2="106"/>
<rect class="hot" x="180" y="122" width="88" height="22"/><text class="on" x="186" y="139">AI 分類</text>
<line class="ln" x1="180" y1="168" x2="268" y2="168"/>
<path class="line" d="M284 110 H316"/><path class="line" d="M308 102 L316 110 L308 118"/>
<rect class="box" x="320" y="70" width="66" height="80"/><path class="line" d="M320 70 L353 108 L386 70"/>
<text x="321" y="178">確認信</text><text x="16" y="262">報名資料進來，AI 分好類，信自動寄出</text>
</svg>"""


def main():
    ap = argparse.ArgumentParser(description="產生 WhoTiger 品牌頁")
    ap.add_argument("--notes", required=True, help="tiger-notes-public 的資料夾")
    ap.add_argument("--out", default="public", help="輸出資料夾（會先清空）")
    ap.add_argument("--config", default=os.path.join(HERE, "site.yaml"))
    ap.add_argument("--explicit-index", action="store_true", help="連結寫成 .../index.html")
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config, encoding="utf-8"))
    Site(cfg, a.notes, a.out, a.explicit_index).run()


if __name__ == "__main__":
    main()
