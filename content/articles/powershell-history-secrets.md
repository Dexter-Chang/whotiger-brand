---
title: 打過的金鑰，還留在 PowerShell 的歷史裡
summary: 畫面上的金鑰已經被遮住，我以為沒事了。其實整行指令早就存進一個純文字檔，關機也不會消失。說明怎麼檢查、怎麼刪，以及下次怎麼打才不會留下來。
date: 2027-01-02
category: security
lang: zh
notes:
  - notes/powershell/PowerShell-指令歷史會留下密鑰-PSReadLine-歷史檔與過濾規則.md
notes_checked: "6e91cd3"
tags:
  - powershell
  - security
  - token
---

# 打過的金鑰，還留在 PowerShell 的歷史裡

> - **問題：**在命令列打過的金鑰，會整行存進一個純文字檔。
> - **容易誤會：**畫面顯示 `[REDACTED]`，只代表畫面有遮。
> - **內建保護：**有，但是只認得幾個固定的字。
> - **做法：**金鑰用輸入的方式放進變數，不要直接打在指令裡。

我在終端機登記一個遠端的 AI 工具，指令裡要帶一把金鑰，寫法大概是這樣：

```powershell
claude mcp add --transport http 名稱 https://example.com/mcp --header "Authorization: Bearer 金鑰"
```

執行完，畫面把金鑰顯示成 `[REDACTED]`，看起來處理得很好。我順手問 AI 這個指令做了什麼，才知道金鑰其實還留在別的地方。

## 遮住的是輸出，不是我打的字

`[REDACTED]` 是那個程式印出來的，它只能管自己的畫面。

可是指令是我打的。PowerShell 有一個功能，會把每一行指令記下來，按上箭頭才能叫出以前打過的內容。這些紀錄存在一個純文字檔裡，關掉視窗、重新開機都還在。

想知道檔案在哪裡：

```powershell
(Get-PSReadLineOption).HistorySavePath
```

## 它有過濾，但是只認得幾個字

PowerShell 知道指令裡可能有機密，所以會過濾。[官方文件](https://learn.microsoft.com/powershell/module/psreadline/about/about_psreadline)列的是這五個字：

`password`、`asplaintext`、`token`、`apikey`、`secret`

指令裡有這些字，原則上就不會寫進檔案。我拿假的金鑰測試它會怎麼判斷：

| 指令裡的寫法 | 會不會存進檔案 |
|---|---|
| `--password 假金鑰` | 不會 |
| `--token 假金鑰` | 不會 |
| `"Authorization: Bearer 假金鑰"` | **會** |
| `"X-Api-Key: 假金鑰"` | **會** |

後面兩種都是很常見的寫法，卻剛好沒有被認出來。`Api-Key` 中間多了一個連字號，就不算 `apikey` 了。

它是在比對文字，不是真的看得懂哪一段是金鑰。

## 檢查自己有沒有留下

這行會數出歷史檔裡有幾行提到 `Bearer`：

```powershell
$p = (Get-PSReadLineOption).HistorySavePath
(Select-String -LiteralPath $p -SimpleMatch 'Bearer' | Measure-Object).Count
```

只讓它回傳數字，是故意的。如果把內容整行印出來，等於又多一個地方看得到金鑰。

數字不是 0 的話：

1. 關掉其他 PowerShell 視窗，用記事本打開那個檔案，刪掉那一行。
2. 只要覺得有可能被別人看過，就到服務的後台換一把新的，讓舊的失效。

第 2 步比較重要。刪檔案只能防止以後被看到，已經被複製走的，刪了也沒有用。

還有一個指令叫 `Clear-History`，名字看起來就是要找的東西。但是它只清目前這個視窗的紀錄，[不會動到那個檔案](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/clear-history)。

## 下次怎麼打

把金鑰放進變數，指令裡只寫變數的名稱：

```powershell
$t = Read-Host '貼上金鑰' -MaskInput
claude mcp add --transport http 名稱 https://example.com/mcp --header "Authorization: Bearer $t"
Remove-Variable t
```

第一行會等你貼上，畫面只顯示星號。這樣歷史裡留下的是 `$t`，不是金鑰本身。`-MaskInput` 要 PowerShell 7.1 以上才有。

也可以自己加過濾規則，把 `Bearer` 和 `Authorization` 也算進去：

```powershell
Set-PSReadLineOption -AddToHistoryHandler {
    param([string]$line)
    if ($line -match 'Bearer|Authorization') { return 'MemoryOnly' }
    return [Microsoft.PowerShell.PSConsoleReadLine]::GetDefaultAddToHistoryOption($line)
}
```

`MemoryOnly` 的意思是，這個視窗裡按上箭頭還找得到，但是不寫進檔案。其他的指令照原本的規則。想要每次都生效，就把它放進 PowerShell 的設定檔 `$PROFILE`。

## 金鑰還可能留在哪裡

- **程式自己的設定檔。** 像這次的工具，登記完就把金鑰存在自己的設定裡，這是它正常運作需要的，只是那個檔案也不能隨便分享。
- **終端機的畫面。** 往上捲就看得到，截圖或分享螢幕之前要留意。

我現在看到畫面上有遮住的符號，會多想一下：它遮的是它印的，還是我打的？
