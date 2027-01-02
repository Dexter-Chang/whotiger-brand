---
title: 備份到 NAS，不用每次整包複製
summary: 我的資料每天只多一兩個檔，卻一直沒有備份。後來改成只複製有變的檔案，舊版另外留著，NAS 連不到就停下來。附一份可以直接改的 PowerShell 腳本。
date: 2027-01-03
category: windows
lang: zh
notes:
  - notes/powershell/PowerShell-增量備份到-NAS-雜湊比對舊版保留與-UNC-路徑.md
notes_checked: "6ef576c"
tags:
  - powershell
  - backup
  - nas
---

# 備份到 NAS，不用每次整包複製

> - **做法：**比對檔案內容，只複製新增或有變的。
> - **舊版：**被改過的檔案先移到 `history`，不直接蓋掉。
> - **路徑：**寫 `\\主機\分享`，不寫 `P:` 這種磁碟代號。
> - **連不到：**直接停下來，不要改寫到別的地方。

我有一個自己用的小工具，每天記一些生活紀錄和花費，一天一個檔。後來請 AI 把整個專案檢查一遍，才發現這些資料完全沒有備份，而且電腦裡只有一顆硬碟，壞了就全部沒了。

原本考慮放雲端，但是裡面有消費紀錄，有點猶豫。剛好家裡的 NAS 恢復連線，就決定放那裡。只是我不想每次都整包複製，因為舊的日子幾乎不會再變。

## 怎麼知道檔案有沒有變

最直覺的是看修改時間，但是檔案複製到 NAS 之後，時間可能和原本的不太一樣，容易判斷錯。

所以改看內容。PowerShell 的 `Get-FileHash` 會替檔案算出一串指紋，預設用 SHA-256。內容一樣，指紋就一樣；改了一個字，指紋就不同。我的檔案都很小，每次全部重算也很快。

## 只留最新一份，還不夠

如果備份只是「讓 NAS 和電腦一樣」，會有一個漏洞：電腦裡的檔案改壞了，下一次備份就把好的那份也蓋掉。

所以分成兩個資料夾：

- `current`：最新的一份。
- `history\時間`：某個檔案有變時，先把舊的那份移過來，再放新的。

備份這邊不刪任何檔案。因為只有變過的才會進 `history`，佔的空間很小。

## 腳本

這是簡化過的版本，用暫存資料夾在 Windows 內建的 5.1 和另外安裝的 7 版都跑過：

```powershell
param([string]$Source, [string]$Dest)
$ErrorActionPreference = 'Stop'

$root = [IO.Path]::GetPathRoot($Dest)
if (-not (Test-Path -LiteralPath $root)) { throw "連不到 $root，這次不備份" }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$new = 0; $changed = 0; $same = 0

foreach ($f in Get-ChildItem -LiteralPath $Source -Recurse -File) {
    $rel  = $f.FullName.Substring($Source.Length).TrimStart('\')
    $cur  = Join-Path "$Dest\current" $rel
    $hash = (Get-FileHash -LiteralPath $f.FullName).Hash

    if (Test-Path -LiteralPath $cur) {
        if ((Get-FileHash -LiteralPath $cur).Hash -eq $hash) { $same++; continue }
    }

    New-Item -ItemType Directory -Force -Path (Split-Path $cur) | Out-Null
    Copy-Item -LiteralPath $f.FullName -Destination "$cur.partial"
    if ((Get-FileHash -LiteralPath "$cur.partial").Hash -ne $hash) { throw "複製後內容不同：$rel" }

    if (Test-Path -LiteralPath $cur) {
        $old = Join-Path "$Dest\history\$stamp" $rel
        New-Item -ItemType Directory -Force -Path (Split-Path $old) | Out-Null
        Move-Item -LiteralPath $cur -Destination $old
        $changed++
    } else { $new++ }
    Move-Item -LiteralPath "$cur.partial" -Destination $cur
}
"新增 $new、更新 $changed、沒變 $same"
```

`Source` 和 `Dest` 都寫完整路徑。腳本裡有中文，存檔要選「UTF-8 含 BOM」，不然 5.1 [會讀成亂碼](powershell-chinese-garbled.md)。

中間那個 `.partial` 是為了斷線準備的。先用暫時的名字複製，核對過內容才改成正式檔名，這樣複製到一半斷掉，也不會把寫一半的檔案當成備份。

## 磁碟代號連不到，NAS 其實好好的

當時我的電腦把 NAS 掛成 `P:`，系統顯示 Unavailable，從 `P:` 讀不到東西。但是改用 `\\主機\分享` 去讀，完全正常。

所以腳本裡直接寫 `\\主機\分享`，不靠磁碟代號。

真的連不到時，就停下來報錯。不要好心改存到別的資料夾，不然會一直以為有備份，其實 NAS 上什麼都沒有。

## 每天自動跑，要看得到失敗

手動跑沒問題之後，我改成工作排程每天固定時間執行。隔天看紀錄，新增、更新的數量都合理，確定是排程自己跑的。

這裡有一個容易漏掉的地方：NAS 連不到的時候，寫在 NAS 上的紀錄也寫不進去。所以成功或失敗，都要在**電腦這邊**另外記一份。

排程如果設成「登入時才執行」，它會用我平常的身分去連 NAS，不用另外存密碼。代價是沒登入的時候不會跑。

## 還有哪些沒有保護到

- **NAS 也在家裡。** 它能防硬碟壞掉和誤刪，但是家裡出事，兩邊可能一起沒了。
- **還沒做過還原演練。** 複製過去之後有逐檔比對內容，但是還沒有真的拿備份還原過一次。

備份有沒有用，要還原過才算數。
