# AGENTS.md

給維護這個專案的人與 AI 編碼工具看的說明。對外介紹寫在 `README.md`。

這是公開 repo，本檔也看得到：不要寫金鑰、token、個人資料或本機路徑。

## 專案概要

WhoTiger 品牌頁（www.whotiger.com）。雜誌編輯風格，純 HTML/CSS 靜態網站。

筆記內容來自公開的 [tiger-notes-public](https://github.com/Dexter-Chang/tiger-notes-public)，由 `build.py` 自動產生，不用手動複製。短文是另外改寫過的文章，原稿就在本 repo 的 `content/articles/`。

## 檔案

| 檔案 | 用途 |
| --- | --- |
| `site.yaml` | 手動內容：刊頭、首頁開頭（主張、自我介紹、實測對照）、本期主題與精選短文（填代號）、社群帳號、分類名稱 |
| `content/articles/*.md` | 短文原稿，檔名就是代號 |
| `static/style.css` | 版面樣式 |
| `static/filter.js` | 列表頁的分類按鈕 |
| `static/avatar.webp` | 首頁開頭的頭像（和 YouTube 頻道相同） |
| `build.py` | 產生器：讀筆記 Markdown，和短文，產生首頁、列表和每篇文章頁 |
| `tools/diagrams/` | 把 Mermaid 流程圖轉成 SVG 的小工具（Node.js），由 `build.py` 呼叫 |
| `public/` | 產生出來的網站（Railway 部署這個資料夾） |
| `tests/` | 測試：`.venv/Scripts/python -m unittest discover tests` |
| `.github/workflows/check.yml` | push 到 `main` 時自動跑測試 |
| `requirements.txt` | Python 套件（固定版本） |
| `Caddyfile` | 伺服器設定與安全標頭（CSP），取代 Railpack 的預設檔 |
| `railpack.json`、`Staticfile` | 告訴 Railway 這是靜態網站、要放 `public/` |

## 怎麼更新網站

沒有排程。網站只在有人於自己電腦產生 `public/`、commit 並 push 到 `main` 之後更新，GitHub 會先自動跑測試，Railway 再部署（服務設定要開 Wait for CI）。

push 到 `main` 後要看檢查結果（`gh run list --limit 1`，或 GitHub 的 Actions 分頁），通過才算上線。沒通過時 Railway 不會部署，要把原因告訴 repo 擁有者，不能只回報「已 push」。檢查內容寫在 `tests/`，設定在 `.github/workflows/check.yml`。

以下任何一項有改動，都要重新產生並把 `public/` 一起 commit：

- tiger-notes-public 有新的筆記
- `content/`、`site.yaml`、`static/`、`build.py`、`requirements.txt`

不要只在 GitHub 網頁上改原稿：網站不會跟著更新。

## 短文

在 `content/articles/` 新增 `<代號>.md`，網址就是 `/articles/<代號>/`：

```markdown
---
title: 標題
summary: 簡短介紹（列表、本期主題和分享預覽都用這段）
date: 2026-12-27
category: ai
notes:
  - notes/<分類>/<檔名>.md
notes_checked: "0fed0e3"
draft: true
tags:
  - python
---

內文……
```

- 代號只能用小寫英文、數字和 `-`。**發布後不要改**，否則舊網址會失效。
- `category` 要在 `site.yaml` 的 `article_categories` 裡：`ai`、`integration`、`data`、`security`、`windows`。
- `notes` 是這篇短文的來源筆記，文末會自動加上 GitHub 完整筆記的連結；`notes_checked` 是內容核對到的 tiger-notes-public commit（要加引號），重新核對後才更新。一篇筆記只能對應一篇短文。沒有來源筆記就兩個都不寫。
- 發布後有實質修改時加 `updated: 日期`。
- `site.yaml` 的 `notes_pages` 目前是 `github`（2027-01-03 切換）：網站只列短文，筆記舊網址變成轉址頁，有短文的轉到短文，其他轉到 GitHub。改回 `full` 再重新產生，就會恢復每篇筆記的網頁。預覽另一種設定：加 `--notes-pages full`；連草稿一起看：再加 `--drafts <草稿資料夾>`（都不能輸出到 `public`）。
- `draft: true` 不發布；確定要發布時刪掉這行。
- 連到另一篇短文時寫 `[文字](另一篇代號.md)`，產生時會換成網址。
- 短文可以放圖片，寫 `![圖片說明](assets/<資料夾>/<檔名>)`，指的是 tiger-notes-public 的 `assets/`（不是本 repo），產生時自動複製。只能用那裡已公開的圖片；路徑有空格或括號時要用 `<>` 包起來。圖片說明要寫清楚圖裡是什麼。找不到圖片時會停止。
- 換本期主題或精選：改 `site.yaml` 的 `feature` 或 `picks`，後面用註解寫中文標題。被換下來的短文網址不變，不需要轉址。
- 代號、分類、連結或必填欄位有錯時，`build.py` 會停止並說明原因，不會清掉原本的 `public/`。

## 在自己電腦產生

第一次先建虛擬環境（套件不裝在全域）：

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
npm ci --ignore-scripts --prefix tools/diagrams
```

流程圖需要 Node.js 20 以上；網站本身仍是純 HTML/CSS，讀者不用下載任何程式。

之後每次（`--notes` 指向 tiger-notes-public 的本機 clone，例如放在本 repo 旁邊）：

```
.venv/Scripts/python build.py --notes ../tiger-notes-public --out public
```

在 Windows 要先設環境變數 `PYTHONUTF8=1`，訊息才不會亂碼。只想預覽、不動 `public/` 時，改用 `--out _preview --explicit-index`（`_preview/` 與 `.venv/` 不進 git）。

## 流量統計與 CSP

- 每頁都由 `build.py` 的 `ANALYTICS` 帶入 Cloudflare Web Analytics，新頁面不用另外設定；舊網址的轉址頁不放，避免重複計算。`"spa": false` 也是為了這個：列表頁的分類按鈕會改網址，不關掉會多算一次瀏覽。代號本來就公開在網頁上，不是密碼。換代號或設定時，`tests/test_public_site.py` 的 `SETTINGS` 要一起改。
- `Caddyfile` 的 CSP 只放行自己網站的檔案、Google Fonts 和那一支統計 script。要用新的外部 script、圖片或嵌入內容時，得先改 CSP，否則瀏覽器會擋掉而且畫面上不會有錯誤訊息。
- 不要在頁面裡直接寫 `<script>` 內容，會被 CSP 擋掉；放成 `static/` 的檔案再引用。

## 修改時注意

- 不要手動改 `public/`：每次產生都會整個清掉重建。樣式改 `static/style.css`。
- `--out` 指定的資料夾會先被整個刪除，不要指到放有其他檔案的地方。
- 動手前和 push 前先 `git pull`。
- 產生結果不能含建置時間或其他每次都不同的內容，否則每次產生都會出現沒有意義的變動。
- Mermaid 區塊會在產生時畫成 SVG；顏色在 `static/style.css` 的 `.diagram`，深淺色共用。太寬的橫向圖會自動改成由上往下排，只影響網站。語法有錯的圖會保留原始碼，並印出「注意：」。升級 mermaid 後要重看幾頁，所有圖都可能變動。
- 首頁開頭的順序是頭像與主張、「看起來／實際一測」對照（`site.yaml` 的 `checks`）、本期主題。整頁只有主張用 `h1`，本期主題用 `h2`。選單的「關於作者」連到開頭這一段，頁尾不再重複。
- `checks` 的內容要和對應短文寫的一致，只有 AI 寫的東西才能寫成 AI 的問題；同一篇不要又放進 `picks`。
- 首頁「最新短文」依更新日期排列。`notes_pages` 是 `full` 時，這一區改列「最新筆記」，另有依建立日期排列的「全部筆記」頁。
- `public/sitemap.xml` 由 `build.py` 自動產生，給搜尋引擎看：只列正式頁面、不列轉址頁，日期取自原稿的 `updated` 或 `date`。發新短文不用另外處理。
- 本期主題的配圖在 `build.py` 的 `FEATURE_ART`（依短文代號），沒有專屬圖的短文會用通用圖 `DEFAULT_ART`。
- tiger-notes-public 新增分類資料夾時，到 `site.yaml` 的 `categories` 補顯示名稱（沒補會直接顯示資料夾名稱）。
- 筆記 Markdown 開頭要有 `---` 欄位區塊，否則會略過；略過的檔案、壞掉的連結與圖片會在產生結束時印出「注意：」。
- 筆記轉出的 HTML 會用 `nh3` 過濾，只保留 `ALLOWED_TAGS` 與 `ALLOWED_ATTRS` 列出的內容。
