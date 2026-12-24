# whotiger-brand

WhoTiger 品牌頁（預計放在 www.whotiger.com）。雜誌編輯風格，純 HTML/CSS 靜態網站。

筆記內容來自公開的 [tiger-notes-public](https://github.com/Dexter-Chang/tiger-notes-public)，由 `build.py` 自動產生，不用手動複製。

## 檔案

| 檔案 | 用途 |
| --- | --- |
| `site.yaml` | 手動內容：刊頭、本期主題、精選短文、社群帳號、關於作者、分類名稱 |
| `static/style.css` | 版面樣式 |
| `build.py` | 產生器：讀筆記 Markdown，產生首頁、筆記列表和每篇文章頁 |
| `public/` | 產生出來的網站（Railway 部署這個資料夾，不要手動改） |
| `railpack.json`、`Staticfile` | 告訴 Railway 這是靜態網站、要放 `public/` |
| `.github/workflows/update-notes.yml` | 每天自動抓最新筆記、重新產生，有變動才 commit |

## 自動更新怎麼運作

1. 你更新 tiger-notes-public（本機知識庫匯出並 push）。
2. 每天台灣時間凌晨 3 點左右，GitHub Actions 抓最新筆記，重新產生 `public/`。
3. 內容有變才 commit；Railway 偵測到新的 commit 就自動部署。

想馬上更新：到這個 repo 的 Actions 頁，選「更新筆記」，按 Run workflow。

改了 `site.yaml`、`build.py` 或 `static/` 並 push 之後，也會自動重新產生一次。

## 在自己電腦產生

```
pip install -r requirements.txt
git clone https://github.com/Dexter-Chang/tiger-notes-public _notes
python build.py --notes _notes --out public
```

產生的檔案內容不含時間，筆記沒變時重跑結果完全一樣。
