---
title: 自己裝過什麼軟體，怎麼記得住
summary: 電腦裡有好幾種安裝工具，久了就忘記裝過什麼、為什麼裝。我改成留一份清單，只記電腦查不到的用途，再定期和電腦對帳。附盤點與查不認得軟體的指令。
date: 2027-01-03
category: windows
lang: zh
notes:
  - notes/powershell/Windows-套件管理-scoop-winget-uv-的更新與盤點.md
notes_checked: "22ce930"
tags:
  - windows
  - winget
  - scoop
---

# 自己裝過什麼軟體，怎麼記得住

> - **清單記什麼：**用途。版本和名稱電腦查得到，用途查不到。
> - **怎麼不漏：**定期對帳，找出「裝了沒記」和「記了不見」。
> - **更新：**工具本身、軟體清單、軟體，是三件不同的事。
> - **原則：**誰裝的，就用誰更新。

有一次要裝四個安全掃描工具，我擔心的是：這樣一直裝下去，久了會忘記自己裝過什麼。

我的電腦裡有 winget、Scoop、uv、npm，都可以用指令裝軟體，另外還有自己下載安裝檔裝的。每一種都只知道自己裝了什麼，沒有一個地方看得到全部。

## 清單只記電腦查不到的事

一開始想的是「裝的時候記下來」。但是哪天直接打了安裝指令，就漏掉了。

所以改成兩件事一起做：

- **清單**：記每個軟體的用途，為什麼裝它。
- **對帳**：拿清單和電腦的實際情況比對，列出「裝了但是沒記」和「記了但是不見」的。

我請 AI 寫了一支小程式來對帳。不寫程式也可以，先把各家的清單匯出來，就有一個起點：

```powershell
winget export --output winget.json --source winget --include-versions
scoop export
uv tool list
npm ls -g --depth=0
```

沒有裝的工具，那一行跳過就好。

對帳時有一個要注意的地方：某個工具查詢失敗，要記成「不知道」，不能當成軟體都不見了。

## winget 匯出的，不是全部

`winget export` 只會匯出它找得到來源的軟體。自己下載安裝檔裝的，它會在畫面上提醒一下，但是不會寫進檔案。偏偏這些就是最容易忘記的。

要看全部，用這個：

```powershell
winget list --details
```

它會一筆一筆列出來，前面有「第幾筆／總共幾筆」，可以確認有沒有漏。本機識別碼是 `ARP\` 開頭的，就是用一般安裝檔裝的軟體。

至於解壓縮就能用的免安裝版，沒有留下登記，這個方法找不到。

## 更新其實分三層

盤點時順便弄清楚一件事。我的 Scoop 清單停了大約八個月沒更新，這時候去裝軟體，裝到的會是八個月前的版本。

| 要更新的 | winget | Scoop |
|---|---|---|
| 工具本身 | `winget upgrade --id Microsoft.AppInstaller --exact` | `scoop update` |
| 有哪些軟體、最新版是多少 | 查詢時會自己更新 | `scoop update` |
| 裝好的軟體 | `winget upgrade --id 軟體代號 --exact` | `scoop update 軟體名稱` |

容易誤會的是 `scoop update`。它不會升級已經裝好的軟體，只是讓 Scoop 知道現在有哪些新版。更新完再用 `scoop status` 看哪些可以升級。

另外，用 winget 裝的就用 winget 更新。如果換成 Scoop 再裝一次，電腦裡就會有兩份，[打指令時不一定跑到哪一份](same-command-two-versions.md)。

## 看到不認得的軟體

盤點的時候，很可能會看到想不起來的名字。先不要急著刪，可以用這兩個只讀不改的指令查：

```powershell
# 誰做的、什麼時候裝的、裝在哪裡
$keys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
Get-ItemProperty $keys -ErrorAction SilentlyContinue |
    Where-Object DisplayName -Match '軟體名稱' |
    Format-List DisplayName, Publisher, InstallDate, InstallLocation

# 有沒有在背景常駐
Get-CimInstance Win32_Service |
    Where-Object PathName -Match '軟體名稱' |
    Format-List Name, State, StartMode, PathName
```

欄位是空白的很常見，不代表有問題。如果還是看不出來，再查執行檔是誰簽署的：

```powershell
Get-AuthenticodeSignature 'C:\完整路徑\程式.exe' | Format-List Status, SignerCertificate
```

沒有簽署也不等於惡意程式，這只是多一條線索。

## 現在做到哪裡

第一次對完帳，清單有一百多筆。軟體都列出來了，只是用途還有九十幾筆沒補，哈哈。

所以如果要開始做，可能不用追求一次補完。新裝的當下就寫一句「為什麼裝」，舊的慢慢補，至少之後不會再增加新的謎。
