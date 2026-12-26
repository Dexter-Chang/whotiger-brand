# AGENTS.md

給維護這個專案的人與 AI 編碼工具看的說明。對外介紹寫在 `README.md`。

這是公開 repo，本檔也看得到：不要寫金鑰、token、個人資料或本機路徑。

## 專案概要

WhoTiger 品牌頁（www.whotiger.com）。雜誌編輯風格，純 HTML/CSS 靜態網站。

筆記內容來自公開的 [tiger-notes-public](https://github.com/Dexter-Chang/tiger-notes-public)，由 `build.py` 自動產生，不用手動複製。

## 檔案

| 檔案 | 用途 |
| --- | --- |
| `site.yaml` | 手動內容：刊頭、本期主題、精選短文、社群帳號、關於作者、分類名稱 |
| `static/style.css` | 版面樣式 |
| `build.py` | 產生器：讀筆記 Markdown，產生首頁、筆記列表和每篇文章頁 |
| `public/` | 產生出來的網站（Railway 部署這個資料夾） |
| `requirements.txt` | Python 套件（固定版本） |
| `railpack.json`、`Staticfile` | 告訴 Railway 這是靜態網站、要放 `public/` |
| `.github/workflows/update-notes.yml` | 每天自動抓最新筆記、重新產生，有變動才 commit |

## 自動更新怎麼運作

1. tiger-notes-public 有新的 push。
2. 每天台灣時間凌晨 3 點左右，GitHub Actions 抓最新筆記，重新產生 `public/`。
3. 內容有變才 commit；Railway 偵測到新的 commit 就自動部署。

Railway 對專案成員以外的帳號推的 commit 要人工核准，所以 workflow 用 repo Secret `NOTES_PUSH_TOKEN`（只能寫本 repo 內容的 fine-grained PAT）推送。沒設這個 Secret 時退回 GitHub 內建機器人，部署要到 Railway 按 Deploy。權杖到期後排程會推送失敗，換一組新的更新 Secret 即可。

想馬上更新：到這個 repo 的 Actions 頁，選「更新筆記」，按 Run workflow。

`build.py`、`site.yaml`、`static/`、`requirements.txt` 有改動並 push 到 `main` 之後，也會自動重新產生一次。

## 在自己電腦產生

```
pip install -r requirements.txt
git clone https://github.com/Dexter-Chang/tiger-notes-public _notes
python build.py --notes _notes --out public
```

套件裝在虛擬環境。只想預覽、不動 `public/` 時，改用 `--out _preview --explicit-index`（`_preview/` 與 `_notes/` 不進 git）。

## 修改時注意

- 不要手動改 `public/`：每次產生都會整個清掉重建。樣式改 `static/style.css`。
- `--out` 指定的資料夾會先被整個刪除，不要指到放有其他檔案的地方。
- 排程會直接 commit 到 `main`，動手前和 push 前先 `git pull`。
- 產生結果不能含建置時間或其他每次都不同的內容，否則排程每天都會多一個 commit。
- 首頁「本期主題」的文字在 `site.yaml`，配圖是 `build.py` 裡的 `FEATURE_SVG`，換主題時兩邊一起改。
- tiger-notes-public 新增分類資料夾時，到 `site.yaml` 的 `categories` 補顯示名稱（沒補會直接顯示資料夾名稱）。
- 筆記 Markdown 開頭要有 `---` 欄位區塊，否則會略過；略過的檔案、壞掉的連結與圖片會在產生結束時印出「注意：」。
- 筆記轉出的 HTML 會用 `nh3` 過濾，只保留 `ALLOWED_TAGS` 與 `ALLOWED_ATTRS` 列出的內容。
