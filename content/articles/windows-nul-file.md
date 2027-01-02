---
title: 刪不掉的 nul 檔案：明明看得到，系統卻說不存在
summary: 資料夾裡多了一個叫 nul 的檔案，刪除時卻說找不到。原因是 Windows 把這個名字留給裝置用。記錄怎麼刪、它可能怎麼跑出來的，以及內建的舊版 PowerShell 會假裝刪掉。
date: 2027-01-03
category: windows
lang: zh
notes:
  - notes/powershell/Windows-保留檔名-nul-檔案怎麼刪除.md
notes_checked: "6ef576c"
tags:
  - windows
  - powershell
  - debugging
---

# 刪不掉的 nul 檔案：明明看得到，系統卻說不存在

> - **問題：**看得到 `nul` 這個檔案，刪除時卻說它不存在。
> - **原因：**`nul` 是 Windows 保留給裝置的名字。
> - **修法：**在完整路徑前面加 `\\?\`，再刪除。
> - **小心：**內建的 PowerShell 5.1 不會報錯，但是檔案還在。

整理專案資料夾的時候，最外層留著一個叫 `nul` 的檔案，大小是 0，看起來沒有用，我就請 AI 幫我刪掉。

結果這種檔案不能用平常的方式刪。

## 看得到，卻說找不到

為了寫這篇，重新做了一個同名的檔案來試。列出資料夾內容，`nul` 就在那裡。但是執行刪除：

```powershell
Remove-Item .\nul
```

得到的是「找不到路徑，因為它不存在」。

因為 `nul` 在 Windows 裡不是一般的名字，它代表一個「丟進去就消失」的裝置。指令看到這個名字，就以為你在說那個裝置，不會去找檔案。

類似的名字還有 `con`、`prn`、`aux`、`com1`、`lpt1` 等等，[微軟的文件](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file)有完整的清單。

## 怎麼刪

在完整路徑前面加上 `\\?\`，意思是請 Windows 不要解讀這串文字，直接交給檔案系統。這樣 `nul` 就只是一個普通的檔名。

如果用的是 PowerShell 7，先看清楚再刪：

```powershell
Get-Item -LiteralPath '\\?\C:\temp\nul' -Force | Select-Object Length, LastWriteTime
Remove-Item -LiteralPath '\\?\C:\temp\nul' -Force
```

把 `C:\temp` 換成檔案所在的資料夾。第一行會顯示大小和時間，確認不是有內容的檔案，再執行第二行。

## 舊版 PowerShell 會假裝刪掉

Windows 內建的是 5.1 版。用同樣的寫法試，沒有任何錯誤訊息，看起來成功了。再列一次資料夾，檔案還在。

更容易誤會的是，用 `Test-Path` 去確認，它會回答 `False`，也就是「不存在」。因為它一開始就看不到這個檔案，不是真的刪掉了。

所以 5.1 改用這一行，請命令提示字元的 `del` 來刪，7 版也能用：

```powershell
cmd /c 'del "\\?\C:\temp\nul"'
```

刪完之後，列一次資料夾確認：

```powershell
Get-ChildItem C:\temp -Force | Select-Object Name
```

有裝 Git 的話，在 Git Bash 裡直接 `rm nul` 也刪得掉。

## 它是怎麼跑出來的

我當時沒有追查那個檔案的來源，所以不能確定。不過有一種情況，在我的電腦上可以重現。

在 Windows 的命令提示字元裡，指令後面加 `> nul`，意思是「結果丟掉，不要顯示」。但是同樣的寫法拿到 Git Bash 裡，它不認得這個裝置，就真的建立了一個叫 `nul` 的檔案。

Git Bash 裡要寫的是 `/dev/null`。

像 Claude Code 在 Windows 上，也會用 Git Bash 執行指令。兩邊的寫法混在一起，就可能留下這種檔案。

## 放著不管會怎樣

它不會佔空間，但是會擋到別的事。在一個測試用的 git 專案裡放了 `nul`，執行 `git add .`，結果整個停下來：

```text
error: short read while indexing nul
error: unable to index file 'nul'
fatal: adding files failed
```

其他正常的檔案也跟著加不進去。如果看到這個訊息，可以先找找看有沒有 `nul`。

## 我學到的事

- **沒有錯誤訊息，不代表做到了。** 這次是列出資料夾才看出來檔案還在。
- **檢查的方法也可能看不到。** `Test-Path` 說不存在，要再用另一種方式確認。
- **指令跨環境要留意。** 同一行 `> nul`，在兩種視窗裡是兩件事。
