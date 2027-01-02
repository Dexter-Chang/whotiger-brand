---
title: Python 程式在 Windows 會遇到的兩個坑：時區和路徑
summary: 同一份 Python 程式，換到 Windows 可能找不到台灣時區，也可能把好好的檔案說成多餘的。兩個都不是程式邏輯寫錯，記錄原因和比較穩的寫法。
date: 2027-01-03
category: windows
lang: zh
notes:
  - notes/python/Python-zoneinfo-在-Windows-要靠-tzdata.md
  - notes/python/Windows-路徑分隔符-用-pathlib-比對檔案清單會誤判.md
notes_checked: "22ce930"
tags:
  - python
  - windows
  - debugging
---

# Python 程式在 Windows 會遇到的兩個坑：時區和路徑

> - **時區：**Windows 沒有 Python 要的時區資料，換個環境就可能出錯。
> - **只用台灣時間：**直接寫 UTC+8，不用裝任何東西。
> - **路徑：**Windows 用 `\`，清單裡寫 `/`，比對就會失敗。
> - **修法：**比對之前都用 `as_posix()` 轉成 `/`。

這兩個坑有一個共同點：程式在某個地方跑得好好的，換個地方就不對。一個會直接報錯，另一個會給你錯的結果。

## 坑一：找不到台灣時區

Python 內建的 `zoneinfo` 可以用名稱指定時區：

```python
from zoneinfo import ZoneInfo

ZoneInfo("Asia/Taipei")
```

在我電腦平常用的 Python 可以跑。但是新建一個乾淨的虛擬環境，同一行就變成：

```text
ZoneInfoNotFoundError: 'No time zone found with key Asia/Taipei'
```

原因是 `zoneinfo` 只負責讀，時區資料要另外有。Linux 通常系統裡就有，[Windows 沒有](https://docs.python.org/3/library/zoneinfo.html)，要靠一個叫 `tzdata` 的套件。我平常的環境能跑，只是剛好裡面已經有它。

**只需要台灣時間的話**，可以不用它。台灣現在沒有日光節約時間，固定加 8 小時就好：

```python
from datetime import datetime, timedelta, timezone

TAIWAN = timezone(timedelta(hours=8))
now = datetime.now(TAIWAN)
```

**需要處理其他國家的時間**，特別是美國、歐洲這種會調整時鐘的，就在專案裡裝 `tzdata`，並且寫進套件清單，換電腦時才不會漏掉。

## 同一個原因，還有一個不報錯的版本

Git Bash 也沒有這份時區資料，但是它不會告訴你。實際跑出來是這樣，當時台灣時間是晚上 11 點 33 分：

| 指令 | 結果 |
|---|---|
| `TZ=Asia/Taipei date +%H:%M` | 15:33，其實是 UTC |
| `TZ=UTC-8 date +%H:%M` | 23:33，正確 |

它認不得 `Asia/Taipei`，就默默當成 UTC。

AI 幫我寫工作日誌時就這樣錯過一次，凌晨 00:52 的紀錄寫成 16:52，後來和另一支程式的時間對不上才發現。

第二種寫法的 `-8` 沒有寫錯。這個格式的正負號和平常相反，`UTC-8` 代表比 UTC 快 8 小時。

## 坑二：好好的檔案，被說成多餘的

有一次另一個 AI 交過來一包檔案，裡面附了一份清單，還有一支檢查程式，用來確認有沒有多出清單以外的檔案。

清單裡的路徑長這樣：

```text
docs/a.md
```

程式在 Windows 上掃描到的，卻是這樣：

```text
docs\a.md
```

對人來說是同一個檔案，對程式來說是兩串不同的文字。結果子資料夾裡的 71 個檔案，全部會被當成多餘的。只有放在最外層的沒事，因為它們的路徑裡沒有斜線。

修法是比對之前，把兩邊都轉成 `/`：

```python
from pathlib import Path

root = Path("package")
known = {"docs/a.md", "readme.md"}

actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
extras = sorted(actual - known)
```

`as_posix()` 不管在哪個系統，給的都是 `/`。寫清單的時候，也統一存成 `/`。

## 順便看到另一個問題

同一支檢查程式還有一個地方：它找到多餘的檔案，會印在畫面上，但是結束時回報的數字還是 0，也就是「成功」。

如果是人在看，會注意到畫面上的字。如果是自動化流程，只看那個數字，就會當成沒事。

所以檢查程式只要發現值得停下來的事，結束碼就不要是 0：

```python
raise SystemExit(1 if extras else 0)
```

那次我們沒有直接相信它的結果。AI 先讀程式碼，看出路徑的問題，再另外用別的方法重算每個檔案的指紋，80 個檔案全部相符，沒有多也沒有少。

## 寫完之後可以試的兩件事

- **在乾淨的虛擬環境跑一次。** 平常的環境裝了太多東西，缺什麼看不出來。
- **測試資料放一個子資料夾。** 只放最外層的檔案，路徑的問題永遠不會出現。
