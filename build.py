#!/usr/bin/env python3
"""WhoTiger 品牌頁產生器。

從 tiger-notes-public 的筆記和本 repo 的 content/articles/（短文）產生：
  public/index.html                       首頁（最新筆記自動列出）
  public/articles/index.html              全部短文列表
  public/articles/<代號>/index.html        每篇短文的文章頁（代號就是檔名）
  public/notes/index.html                 全部筆記列表（可按分類切換）
  public/notes/<分類>/<檔名>/index.html    每篇筆記的文章頁
  public/assets/...                       筆記和短文用到的圖片
  public/sitemap.xml                      給搜尋引擎的網址清單
site.yaml 的 notes_pages 設成 github 時，網站只列短文：筆記不產生文章頁，舊網址改成轉址頁。

用法：
  python build.py --notes 路徑/到/tiger-notes-public --out public
  加 --drafts 資料夾 會把那裡的短文草稿也放進來（只供預覽，不能輸出到 public）
  加 --explicit-index 會把資料夾連結寫成 .../index.html（給本機直接開檔或預覽用）

輸出不含建置時間，內容沒變時重跑會得到一模一樣的檔案，每次產生才不會多出沒意義的變動。
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse

import nh3
import yaml
from markdown_it import MarkdownIt

HERE = os.path.dirname(os.path.abspath(__file__))
ARTICLES_DIR = os.path.join(HERE, "content", "articles")
DIAGRAM_TOOL = os.path.join(HERE, "tools", "diagrams")
DIAGRAM_MIN_SCALE = 0.875  # 螢幕太窄時最多縮到這個比例（字 16px → 14px），再窄就左右捲動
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
    def __init__(self, cfg, notes_dir, out_dir, explicit_index, drafts_dir=None):
        self.cfg = cfg
        self.notes_dir = os.path.abspath(notes_dir)
        self.out = os.path.abspath(out_dir)
        self.explicit = explicit_index
        self.drafts_dir = os.path.abspath(drafts_dir) if drafts_dir else None
        mode = cfg.get("notes_pages", "full")
        if mode not in ("full", "github"):
            sys.exit(f"site.yaml 的 notes_pages 只能是 full 或 github：{mode}")
        self.show_notes = mode == "full"
        self.cats = cfg.get("categories", {})
        self.notes = []
        self.articles = []
        self.by_src = {}
        self.problems = []
        self.images = {}  # 網站上的路徑 → 原始檔；清空輸出資料夾之後才複製
        self.diagrams = {}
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
                    "cat_label": self.cats.get(cat, cat),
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

    def load_articles(self):
        """讀 content/articles/ 的短文。這些是自己維護的內容，有錯就停止，不略過。"""
        cats = self.cfg.get("article_categories", {})
        by_rel = {n["rel_src"]: n for n in self.notes}
        files = [(ARTICLES_DIR, f) for f in sorted(os.listdir(ARTICLES_DIR))]
        if self.drafts_dir:
            files += [(self.drafts_dir, f) for f in sorted(os.listdir(self.drafts_dir))]
        for folder, f in files:
            if not f.endswith(".md"):
                continue
            src, slug = os.path.join(folder, f), f[:-3]
            with open(src, encoding="utf-8") as fh:
                m = re.match(r"---\n(.*?)\n---\n(.*)", fh.read(), re.S)
            if not m:
                sys.exit(f"短文沒有開頭欄位：{f}")
            if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
                sys.exit(f"短文檔名只能用小寫英文、數字和 -：{f}")
            fm = yaml.safe_load(m.group(1)) or {}
            if fm.get("draft") and folder != self.drafts_dir:
                continue
            if any(a["slug"] == slug for a in self.articles):
                sys.exit(f"短文代號重複：{slug}")
            missing = [k for k in ("title", "summary", "date", "category") if not fm.get(k)]
            if missing:
                sys.exit(f"短文缺少欄位 {'、'.join(missing)}：{f}")
            if fm["category"] not in cats:
                sys.exit(f"短文分類「{fm['category']}」不在 site.yaml 的 article_categories：{f}")
            sources = fm.get("notes") or []
            if not isinstance(sources, list):
                sys.exit(f"短文的 notes 要寫成清單：{f}")
            for rel in sources:
                if rel not in by_rel:
                    sys.exit(f"短文的來源筆記不在公開版：{f} → {rel}")
                if by_rel[rel].get("article"):
                    sys.exit(f"一篇筆記只能對應一篇短文：{rel}（{by_rel[rel]['article']['slug']}、{slug}）")
            if sources and not re.fullmatch(r"[0-9a-f]{7,40}", str(fm.get("notes_checked") or "")):
                sys.exit(f"短文有來源筆記時，notes_checked 要填核對到的 tiger-notes-public commit（加引號）：{f}")
            article = {
                "src": src,
                "rel_src": f"content/articles/{f}",
                "slug": slug,
                "cat": fm["category"],
                "cat_label": cats[fm["category"]],
                "url": f"articles/{slug}/",
                "title": str(fm["title"]),
                "summary": str(fm["summary"]),
                "tags": [str(t) for t in (fm.get("tags") or [])],
                "created": str(fm["date"]),
                "updated": str(fm.get("updated") or fm["date"]),
                "sources": [by_rel[rel] for rel in sources],
                "body": self.split_summary(m.group(2))[1],
                "is_article": True,
            }
            for note in article["sources"]:
                note["article"] = article
            self.articles.append(article)
            self.by_src[os.path.normpath(src)] = article
        self.articles.sort(key=lambda a: (a["created"], a["title"]), reverse=True)
        self.render_diagrams((self.notes if self.show_notes else []) + self.articles)
        # 先轉換內文：連結有錯時，在清空輸出資料夾之前就停止
        for a in self.articles:
            a["html"] = self.render_body(a)

    def pick_article(self, slug, where):
        """用代號找短文；找不到就停止，並列出可以用的代號。"""
        for a in self.articles:
            if a["slug"] == slug:
                return a
        listing = "\n".join(f"  {a['slug']}  # {a['title']}" for a in self.articles)
        sys.exit(f"site.yaml 的 {where} 找不到短文「{slug}」。可用的代號：\n{listing}")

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

    # ---------- 流程圖 ----------
    def render_diagrams(self, docs):
        """把所有 Mermaid 區塊一次轉成 SVG，存進 self.diagrams（原始碼 → 結果）。"""
        where = {}
        for doc in docs:
            for tok in self.md.parse(doc["body"]):
                if is_mermaid(tok):
                    where.setdefault(tok.content, doc["rel_src"])
        if not where:
            return
        if not os.path.isdir(os.path.join(DIAGRAM_TOOL, "node_modules")):
            sys.exit("還沒安裝流程圖工具，請先執行：npm ci --ignore-scripts --prefix tools/diagrams")
        try:
            done = subprocess.run(["node", os.path.join(DIAGRAM_TOOL, "render.mjs")],
                                  input=json.dumps(list(where)), capture_output=True,
                                  encoding="utf-8", check=False)
        except FileNotFoundError:
            sys.exit("找不到 Node.js（20 以上），流程圖需要它才能產生。")
        if done.returncode != 0:
            sys.exit(f"流程圖工具執行失敗：\n{done.stderr}")
        for source, result in zip(where, json.loads(done.stdout), strict=True):
            if "error" in result:
                self.problems.append(f"流程圖有語法錯誤，頁面改顯示原始碼：{where[source]}：{result['error']}")
            else:
                self.diagrams[source] = result

    def diagram_html(self, source, number):
        """一張流程圖的 HTML；number 是這一頁的第幾張，用來讓 id 不重複。"""
        d = self.diagrams[source]
        svg = d["svg"].replace("DIAGRAM-ID", f"diagram-{number}")
        texts = re.findall(r"<text[^>]*>(.*?)</text>", svg, re.S)
        words = [html.unescape(re.sub(r"<[^>]+>", "", t)).strip() for t in texts]
        label = esc("流程圖，內容：" + "、".join(w for w in words if w))
        svg = svg.replace('role="img"', f'role="img" aria-label="{label}"', 1)
        # 拿掉 SVG 自帶的寬度上限，改由這裡決定，才能跟著版面縮放
        svg = re.sub(r"max-width:[\d.]+px;?", "", svg, count=1)
        size = f"width:{d['width']:g}px;min-width:{d['width'] * DIAGRAM_MIN_SCALE:g}px;"
        svg = svg.replace('style="', f'style="{size}', 1)
        return f'<div class="diagram" tabindex="0">{svg}</div>'

    # ---------- Markdown ----------
    def render_body(self, note):
        tokens = self.md.parse(cjk_bold(note["body"]))
        src_dir = os.path.dirname(note["src"])
        drawn = []
        for tok in tokens:
            if is_mermaid(tok) and tok.content in self.diagrams:
                drawn.append(self.diagram_html(tok.content, len(drawn) + 1))
                # 先放佔位段落，過濾 HTML 之後才換成 SVG（SVG 由自己的工具產生，不經過過濾）
                tok.type, tok.tag, tok.content = "html_block", "", f"<p>{DIAGRAM_MARK}{len(drawn)}@</p>\n"
            for t in (tok.children or []):
                if t.type == "link_open":
                    t.attrSet("href", self.fix_link(note, src_dir, t.attrGet("href") or ""))
                elif t.type == "image":
                    t.attrSet("src", self.fix_image(note, src_dir, t.attrGet("src") or ""))
        raw = self.md.renderer.render(tokens, self.md.options, {})
        clean = nh3.clean(raw, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS,
                          url_schemes={"http", "https", "mailto"}, link_rel="noopener")
        for i, block in enumerate(drawn, 1):
            clean = clean.replace(f"<p>{DIAGRAM_MARK}{i}@</p>", block)
        return clean.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")

    def fix_link(self, note, src_dir, href):
        if not href or re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I) or href.startswith("#"):
            return href
        path, _, frag = urllib.parse.unquote(href).partition("#")
        target = os.path.normpath(os.path.join(src_dir, path))
        if target in self.by_src:
            found = self.by_src[target]
            if not self.show_notes and not found.get("is_article"):
                if not found.get("article"):
                    return self.gh_url(found["rel_src"])
                found = found["article"]
            return self.href(note["url"], found["url"])
        if os.path.exists(target) and target.startswith(self.notes_dir + os.sep):
            return self.gh_url(os.path.relpath(target, self.notes_dir).replace(os.sep, "/"))
        if note.get("is_article"):
            sys.exit(f"短文的連結找不到目標：{note['rel_src']} → {href}")
        self.problems.append(f"連結找不到目標：{note['rel_src']} → {href}")
        return self.gh_url(note["rel_src"])

    def fix_image(self, note, src_dir, src):
        if not src or re.match(r"^(https?|data):", src, re.I):
            return src
        path = urllib.parse.unquote(src)
        # 短文不在 tiger-notes-public 裡，寫 assets/... 就是指那裡已公開的圖片
        base = self.notes_dir if note.get("is_article") else src_dir
        target = os.path.normpath(os.path.join(base, path))
        assets = os.path.join(self.notes_dir, "assets")
        if target.startswith(assets + os.sep) and os.path.isfile(target):
            rel = os.path.relpath(target, self.notes_dir).replace(os.sep, "/")
            self.images[rel] = target
            return self.href(note["url"], rel)
        if note.get("is_article"):
            sys.exit(f"短文的圖片找不到（要寫 tiger-notes-public 裡的 assets/資料夾/檔名，或外部網址）：{note['rel_src']} → {src}")
        self.problems.append(f"圖片找不到：{note['rel_src']} → {src}")
        return ""

    # ---------- 版面 ----------
    def page(self, url, title, desc, main, current, small=True, share=False):
        s = self.cfg["site"]
        h = lambda to: self.href(url, to)
        navs = [("本期主題", "#feature" if url == "index.html" else h("index.html") + "#feature", None),
                ("短文", h("articles/"), "articles"),
                ("最新筆記" if self.show_notes else "最新短文",
                 "#latest" if url == "index.html" else h("index.html") + "#latest", None),
                ("全部筆記", h("notes/"), "notes") if self.show_notes else None,
                ("追蹤", "#follow" if url == "index.html" else h("index.html") + "#follow", None),
                ("關於作者", "#about" if url == "index.html" else h("index.html") + "#about", None)]
        nav = "\n".join(f'<a href="{esc(link)}"{" aria-current=\"page\"" if key and key == current else ""}>{label}</a>'
                        for label, link, key in filter(None, navs))
        home = "#main" if url == "index.html" else h("index.html")
        # 分享預覽：貼到 LINE、Threads 等地方時顯示的標題與摘要
        page_url = esc(s["url"].rstrip("/") + "/" + re.sub(r"index\.html$", "", url))
        og = f"""<link rel="canonical" href="{page_url}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="{esc(s['name'])}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{page_url}">
""" if share else ""
        return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{og}{FONTS}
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
{ANALYTICS}
</body>
</html>
"""

    def card(self, from_url, n, show_updated=False):
        day = n["created"]
        if show_updated and n["updated"] != n["created"]:
            day = f"更新 {n['updated']}"
        return (f'<article class="card" data-cat="{esc(n["cat"])}"><div class="m">{esc(n["cat_label"])}・{esc(day)}</div>'
                f'<h3><a href="{esc(self.href(from_url, n["url"]))}">{esc(n["title"])}</a></h3>'
                f'<p>{esc(plain(n["summary"]))}</p></article>')

    def build_home(self):
        c, url = self.cfg, "index.html"
        f, chosen = self.feature, self.picks
        items = self.notes if self.show_notes else self.articles
        recent = sorted(items, key=lambda n: (n["updated"], n["created"], n["title"]), reverse=True)
        latest = "\n".join(self.card(url, n, show_updated=True) for n in recent[: int(c.get("latest_count", 6))])
        picks = "\n".join(f'<li><div class="m">{esc(p["cat_label"])}・{esc(p["created"])}</div>'
                          f'<a href="{esc(self.href(url, p["url"]))}">{esc(p["title"])}</a></li>' for p in chosen)
        f_url = esc(self.href(url, f["url"]))
        if self.show_notes:
            head, lead = "最新筆記", "邊學邊做時整理的筆記，最近新增或更新的排在前面。"
            more = f'<a href="{esc(self.href(url, "notes/"))}">看全部 {len(self.notes)} 篇筆記</a>'
        else:
            head, lead = "最新短文", "從筆記和實作裡整理出來的短文，最近新增或更新的排在前面。"
            more = f'<a href="{esc(self.href(url, "articles/"))}">看全部 {len(self.articles)} 篇短文</a>'
        social = "\n".join(
            f'<div class="ch"><div class="t">{esc(s["kind"])}</div><div class="h">'
            + (f'<a href="{esc(s["url"])}">{esc(s["name"])}</a>' if s.get("url") else esc(s["name"]))
            + f'</div><p>{esc(s["handle"])}</p></div>' for s in c.get("social", []))
        wl = c.get("work_link") or {}
        claim = "".join(f"<span>{esc(part)}</span>" for part in c["claim"])
        checks = "\n".join(
            f'<li><div class="looks"><span class="k">看起來</span>{esc(k["looks"])}</div>'
            f'<div class="result"><span class="k">實際一測</span>{esc(k["result"])}</div>'
            f'<a href="{esc(self.href(url, a["url"]))}" aria-label="看過程：{esc(a["title"])}">看過程</a></li>'
            for k, a in self.checks)
        main = f"""<section id="about">
<div class="who">
<img class="avatar" src="{esc(self.href(url, 'avatar.webp'))}" width="208" height="208" alt="小虎和貓咪的插畫頭像">
<div>
<h1>{claim}</h1>
<p>{esc(c['about'])}</p>
{f'<a class="work" href="{esc(wl["url"])}">{esc(wl["text"])}</a>' if wl else ''}
</div>
</div>
{f'<ul class="checks">{chr(10)}{checks}{chr(10)}</ul>' if checks else ''}
</section>

<section id="feature">
<div class="text">
<div class="kicker">本期主題・{esc(f['cat_label'])}</div>
<h2><a href="{f_url}">{esc(f['title'])}</a></h2>
<p>{esc(f['summary'])}</p>
<a class="more" href="{f_url}">讀全文</a>
</div>
<div class="art">{FEATURE_ART.get(f['slug'], DEFAULT_ART)}</div>
</section>

<section id="latest">
<h2>{head}</h2>
<p class="lead">{lead}</p>
<div class="grid">
{latest}
</div>
<div class="links">{more}</div>
</section>

<section id="picks">
<h2>{esc(c.get('picks_title', '精選短文'))}</h2>
<p class="lead">{esc(c.get('picks_note', ''))}</p>
<ul class="picks">
{picks}
</ul>
<div class="links"><a href="{esc(self.href(url, 'articles/'))}">看全部 {len(self.articles)} 篇短文</a></div>
</section>

<section id="follow" class="last">
<h2>在別的地方找到我</h2>
<div class="row">
{social}
</div>
</section>"""
        s = c["site"]
        self.write(url, self.page(url, f"{s['name']}｜{s['tagline']}", s["description"], main, "home", small=False))

    def filters(self, items, labels):
        """列表頁的分類按鈕與顯示篇數。"""
        counts = {}
        for n in items:
            counts[n["cat"]] = counts.get(n["cat"], 0) + 1
        order = [k for k in labels if k in counts] + sorted(k for k in counts if k not in labels)
        buttons = [f'<button type="button" data-f="" aria-pressed="true">全部（{len(items)}）</button>']
        buttons += [f'<button type="button" data-f="{esc(k)}" aria-pressed="false">{esc(labels.get(k, k))}（{counts[k]}）</button>'
                    for k in order]
        rows = "\n".join(buttons)
        return f"""<div class="filters" role="group" aria-label="依分類切換">
{rows}
</div>
<p class="count" id="count" aria-live="polite">顯示全部 {len(items)} 篇</p>"""

    def build_article_list(self):
        url, s = "articles/index.html", self.cfg["site"]
        cards = "\n".join(self.card(url, a) for a in self.articles)
        main = f"""<section class="last">
<div class="crumb"><a href="{esc(self.href(url, 'index.html'))}">首頁</a>・短文</div>
<h1 class="page-title">短文</h1>
<p class="lead">共 {len(self.articles)} 篇，最新的在前。從筆記和實作裡挑出來，重新寫成好讀的版本。</p>
{self.filters(self.articles, self.cfg.get("article_categories", {}))}
<div class="grid" id="list">
{cards}
</div>
</section>
<script src="{esc(self.href(url, 'filter.js'))}"></script>"""
        self.write(url, self.page(url, f"短文｜{s['name']}", f"{s['name']} 的短文：實作與除錯的過程。", main, "articles", share=True))

    def build_article(self, a):
        url, s = a["url"] + "index.html", self.cfg["site"]
        tags = "".join(f"<span>#{esc(t)}</span>" for t in a["tags"])
        list_url = esc(self.href(url, "articles/"))
        wl = self.cfg.get("work_link") or {}
        dates = esc(a["created"]) + (f"・更新 {esc(a['updated'])}" if a["updated"] != a["created"] else "")
        full = ""
        if a["sources"]:
            links = "、".join(f'<a href="{esc(self.gh_url(n["rel_src"]))}">{esc(n["title"])}</a>' for n in a["sources"])
            full = f'<p class="full">想看指令和細節，完整筆記在 GitHub：{links}</p>\n'
        work = f'<span>想一起做事？<a href="{esc(wl["url"])}">{esc(wl["text"])}</a></span>' if wl else ""
        main = f"""<div class="post">
<div class="crumb"><a href="{esc(self.href(url, 'index.html'))}">首頁</a>・<a href="{list_url}">短文</a></div>
<h1>{esc(a['title'])}</h1>
<div class="meta">{esc(a['cat_label'])}・{dates}</div>
{f'<div class="tags">{tags}</div>' if tags else ''}
<div class="body">
{a['html']}
</div>
{full}<div class="source"><a href="{list_url}">看全部短文</a>{work}</div>
</div>"""
        self.write(url, self.page(url, f"{a['title']}｜{s['name']}", a["summary"], main, "articles", share=True))

    def build_list(self):
        url = "notes/index.html"
        cards = "\n".join(self.card(url, n) for n in self.notes)
        main = f"""<section class="last">
<div class="crumb"><a href="{esc(self.href(url, 'index.html'))}">首頁</a>・全部筆記</div>
<h2 style="margin-top:12px">全部筆記</h2>
<p class="lead">共 {len(self.notes)} 篇，依建立日期排列，最新的在前。原始檔放在 <a href="{esc(self.cfg.get('notes_repo', ''))}">GitHub</a>。</p>
{self.filters(self.notes, self.cats)}
<div class="grid" id="list">
{cards}
</div>
</section>
<script src="{esc(self.href(url, 'filter.js'))}"></script>"""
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

    def build_redirects(self):
        """筆記不放網站時，舊網址轉到對應的短文；沒有短文的轉到 GitHub 的完整筆記。"""
        base = self.cfg["site"]["url"].rstrip("/") + "/"
        pages = [("notes/index.html", self.href("notes/index.html", "articles/"), base + "articles/", "短文")]
        for n in self.notes:
            url, a = n["url"] + "index.html", n.get("article")
            if a:
                pages.append((url, self.href(url, a["url"]), base + a["url"], a["title"]))
            else:
                pages.append((url, self.gh_url(n["rel_src"]), self.gh_url(n["rel_src"]), n["title"]))
        for url, link, canonical, title in pages:
            self.write(url, f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<link rel="canonical" href="{esc(canonical)}">
<meta http-equiv="refresh" content="0; url={esc(link)}">
</head>
<body>
<p>這一頁已經搬到：<a href="{esc(link)}">{esc(title)}</a></p>
</body>
</html>
""")

    def build_sitemap(self):
        """給搜尋引擎的網址清單：只列正式頁面，轉址頁不列。日期取自原稿，不用建置時間。"""
        base = self.cfg["site"]["url"].rstrip("/") + "/"
        items = self.articles + (self.notes if self.show_notes else [])
        latest = lambda docs: max((d["updated"] for d in docs), default="")
        pages = [("", latest(items)), ("articles/", latest(self.articles))]
        if self.show_notes:
            pages.append(("notes/", latest(self.notes)))
        pages += sorted((d["url"], d["updated"]) for d in items)
        rows = []
        for url, day in pages:
            # 網址裡的中文要先編碼；日期格式不對就不寫，沒有日期也是合格的 sitemap
            loc = esc(base + urllib.parse.quote(urllib.parse.unquote(url)))
            mod = f"<lastmod>{day}</lastmod>" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) else ""
            rows.append(f"<url><loc>{loc}</loc>{mod}</url>")
        self.write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
                   '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                   + "\n".join(rows) + "\n</urlset>\n")

    def write(self, url, text):
        path = os.path.join(self.out, *url.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)

    def copy_images(self):
        for rel, src in sorted(self.images.items()):
            dest = os.path.join(self.out, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copyfile(src, dest)

    def run(self):
        # 先讀完、檢查完，再清空輸出資料夾
        self.load()
        if not self.notes:
            sys.exit("找不到任何筆記，停止（避免把網站清空）。")
        self.load_articles()
        self.feature = self.pick_article(self.cfg["feature"], "feature")
        self.checks = [(k, self.pick_article(k["article"], "checks")) for k in self.cfg.get("checks") or []]
        self.picks = [self.pick_article(slug, "picks") for slug in self.cfg.get("picks") or []]
        if self.feature in self.picks:
            self.picks.remove(self.feature)
            self.problems.append(f"本期主題同時列在 picks，精選短文已略過：{self.feature['slug']}")
        if os.path.isdir(self.out):
            shutil.rmtree(self.out)
        os.makedirs(self.out)
        for name in ("style.css", "filter.js", "avatar.webp"):
            shutil.copyfile(os.path.join(HERE, "static", name), os.path.join(self.out, name))
        if self.show_notes:
            for n in self.notes:
                self.build_note(n)
            self.build_list()
        else:
            self.build_redirects()
        for a in self.articles:
            self.build_article(a)
        self.build_article_list()
        self.build_home()
        self.build_sitemap()
        self.copy_images()
        print(f"完成：{len(self.notes)} 篇筆記、{len(self.articles)} 篇短文 → {self.out}")
        for p in self.problems:
            print("注意：" + p)


DIAGRAM_MARK = "@@whotiger-diagram-"

# Cloudflare Web Analytics：代號會公開在網頁原始碼裡，不是密碼；兩個網站（www、dexter）共用
# Caddyfile 的 CSP 只放行這支 script，換網址時兩邊要一起改
ANALYTICS = ('<script type="module" src="https://static.cloudflareinsights.com/beacon.min.js" '
             """data-cf-beacon='{"token": "aa682f3245f547a0a55950604c930f85", "spa": false}'></script>""")


def is_mermaid(tok):
    return tok.type == "fence" and tok.info.strip().split(" ")[0] == "mermaid"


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


# 本期主題的配圖：左邊是短文代號；沒列在這裡的短文用 DEFAULT_ART
FEATURE_ART = {"gas-gemini-form-classify": """<svg viewBox="0 0 400 300" role="img" aria-label="流程圖：表單送出，AI 分類寫回試算表，再寄出確認信">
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
</svg>"""}

DEFAULT_ART = """<svg viewBox="0 0 400 300" aria-hidden="true">
<rect class="box" x="118" y="34" width="196" height="232"/>
<rect class="box" x="86" y="58" width="196" height="232"/>
<rect class="hot" x="108" y="82" width="86" height="22"/>
<line class="ln" x1="110" y1="134" x2="258" y2="134"/><line class="ln" x1="110" y1="162" x2="258" y2="162"/>
<line class="ln" x1="110" y1="190" x2="236" y2="190"/><line class="ln" x1="110" y1="218" x2="250" y2="218"/>
<line class="ln" x1="110" y1="246" x2="190" y2="246"/>
</svg>"""


def main():
    ap = argparse.ArgumentParser(description="產生 WhoTiger 品牌頁")
    ap.add_argument("--notes", required=True, help="tiger-notes-public 的資料夾")
    ap.add_argument("--out", default="public", help="輸出資料夾（會先清空）")
    ap.add_argument("--config", default=os.path.join(HERE, "site.yaml"))
    ap.add_argument("--explicit-index", action="store_true", help="連結寫成 .../index.html")
    ap.add_argument("--drafts", help="另外放進短文草稿的資料夾，只供預覽")
    ap.add_argument("--notes-pages", choices=("full", "github"), help="預覽用：暫時蓋過 site.yaml 的 notes_pages")
    a = ap.parse_args()
    if (a.drafts or a.notes_pages) and os.path.abspath(a.out) == os.path.join(HERE, "public"):
        sys.exit("--drafts 和 --notes-pages 只供預覽，不能輸出到 public。")
    cfg = yaml.safe_load(open(a.config, encoding="utf-8"))
    if a.notes_pages:
        cfg["notes_pages"] = a.notes_pages
    Site(cfg, a.notes, a.out, a.explicit_index, a.drafts).run()


if __name__ == "__main__":
    main()
