---
title: PowerShell 腳本裡的中文變亂碼，還說我語法錯誤
summary: 同一個腳本，自己跑正常，換個地方執行就變亂碼，還報語法錯誤。原因是 Windows 上有兩個 PowerShell，讀檔的方式不一樣。附上修法，以及另外兩個版本不同造成的坑。
date: 2027-01-02
category: windows
lang: zh
notes:
  - notes/powershell/PowerShell-編碼陷阱-無-BOM-UTF-8-腳本變亂碼.md
  - notes/powershell/PowerShell-5.1-與-7-的差異陷阱-Include-不過濾與-JSON-日期轉換.md
notes_checked: "6e91cd3"
tags:
  - powershell
  - windows
  - encoding
---

# PowerShell 腳本裡的中文變亂碼，還說我語法錯誤

> - **問題：**腳本裡有中文，執行時變亂碼，或出現奇怪的語法錯誤。
> - **原因：**內建的 PowerShell 5.1，把 UTF-8 的檔案當成 Big5 讀。
> - **修法：**`.ps1` 存成「UTF-8 with BOM」。
> - **順便注意：**5.1 和 7 還有其他不一樣的地方，兩版都要跑的腳本，兩版都要測。

這個坑我是在做自己的小工具時第一次遇到的。安裝腳本另外開一個視窗執行，中文就壞掉了，還跳出語法錯誤。

看到語法錯誤，很自然會去找哪裡少了引號。但是程式其實沒有寫錯。

## 電腦裡有兩個 PowerShell

| | Windows PowerShell 5.1 | PowerShell 7 |
|---|---|---|
| 執行檔 | `powershell.exe` | `pwsh.exe` |
| 怎麼來的 | Windows 內建 | 自己另外裝 |
| 沒有標記的檔案當成什麼 | 系統的舊編碼，繁體中文是 Big5 | UTF-8 |

現在的編輯器大多存成 UTF-8，7 版讀起來沒問題，5.1 就會讀錯。

麻煩的是，你不一定知道現在跑的是哪一個。工作排程和 `.cmd` 檔裡只要寫 `powershell.exe`，用的就是 5.1。所以自己測試正常，交給排程就壞掉。

想確認的話，執行這行：

```powershell
$PSVersionTable.PSVersion
```

## 亂碼為什麼會變成語法錯誤

一個中文字，UTF-8 通常用 3 個位元組存，Big5 用 2 個。用 Big5 的方式去切 UTF-8 的內容，一定會對不齊。

對不齊的時候，最後剩下的那個位元組會把**後面的符號**一起吃掉。下面這兩行，用 5.1 執行就會失敗：

```powershell
$s = "中"
Write-Output "ok"
```

「中」的最後一個位元組，把結尾的引號吃掉了。PowerShell 找不到字串的結尾，就回報「字串遺漏結尾字元」，而且指的是第 2 行，不是真正有問題的第 1 行。

所以看到中文附近有莫名其妙的語法錯誤，先查編碼，再查程式。

## 修法：在檔案開頭加一個標記

BOM 是放在檔案最前面的幾個位元組，用來告訴程式「我是 UTF-8」。平常在編輯器裡看不到它，但是 5.1 看到就會用對的方式讀。

在 VS Code 點右下角的編碼，選「以編碼儲存」，再選「UTF-8 with BOM」。也可以在設定裡寫好，以後 PowerShell 檔案都這樣存：

```json
"[powershell]": { "files.encoding": "utf8bom" }
```

同樣那兩行，我存成含 BOM 再用 5.1 執行，就正常了。

不過 BOM 不是每種檔案都要加。JSON、設定檔、Python 程式都不用，有些程式看到它反而會出錯。

另一個做法，是把 `powershell.exe` 換成 `pwsh.exe`。前提是那台電腦有裝 7 版，要給別人用的腳本就不一定了。

## 另外兩個不會報錯的差別

亂碼至少看得出來。下面這兩個不會有任何錯誤訊息，更難發現。

**5.1 的 `-Include` 可能沒有作用。** 我用這行找指定的檔名，7 版只列出 `argv.txt`，5.1 卻把所有檔案都列出來：

```powershell
Get-ChildItem -LiteralPath $dir -Recurse -File -Include 'argv.txt'
```

改成列出來之後自己過濾，兩版的結果就一樣了：

```powershell
Get-ChildItem -LiteralPath $dir -Recurse -File |
    Where-Object { $_.Name -eq 'argv.txt' }
```

**7 版會把 JSON 裡的時間改成日期物件。** 5.1 讀進來是原本的文字 `2026-12-31T10:00:00`，7 版再轉回文字，會變成 `12/31/2026 10:00:00`。

如果拿這段文字來排序，月份排在最前面，2026 年 12 月就會排在 2027 年 1 月後面，一跨年順序就錯了。排序之前，要先統一轉成年份在前面的格式。

## 我現在的做法

- 會交給排程，或給別人雙擊執行的 `.ps1`，一律存成含 BOM。
- 兩版都可能用到的腳本，兩版各完整跑一次。
- 臨時寫的測試腳本也要加。有一次跳出一長串語法錯誤，結果壞的是測試檔，不是被測的程式。

「在我的電腦上可以跑」這句話，有時候要再多問一句：是哪一個 PowerShell？
