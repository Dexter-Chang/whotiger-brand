---
title: repo 公開之前，我會先檢查什麼
summary: 檔案都掃過了，沒有密碼，也沒有信箱。結果信箱藏在每一次的存檔紀錄裡。整理我把專案公開之前會看的幾個地方，還有已經公開了才發現的話，怎麼補救。
date: 2027-01-03
category: security
lang: zh
notes:
  - notes/git/公開-repo-前清掉-commit-裡的個人信箱.md
  - notes/git/哪些設定檔該推上-GitHub-gitignore-gitattributes-與-AI-說明檔.md
notes_checked: "139e459"
tags:
  - git
  - github
  - privacy
---

# repo 公開之前，我會先檢查什麼

> - **容易漏的：**信箱不在檔案裡，在每一筆 commit 裡。
> - **設定檔：**大家都要遵守的才上傳，自己的和機密不傳。
> - **已經上傳過的：**之後再忽略，舊的內容還在歷史裡。
> - **最好的時機：**第一次推上去之前。

有一個專案準備公開，檔案都掃過一遍，沒有密碼，也沒有我的信箱。

後來檢查 commit，才發現前兩筆的作者，寫的是我自己的 Gmail。

## 信箱藏在存檔紀錄裡

git 每存一次檔（commit），就會記下是誰做的，包含名字和信箱。這些不在任何檔案裡，所以搜尋檔案內容找不到。但是專案公開之後，任何人都看得到。

用這一行，可以列出整個歷史用過的信箱：

```bash
git log --all --format='%ae%n%ce' | sort -u
```

這是 Git Bash 的寫法。在 PowerShell 裡，把最後的 `sort -u` 換成 `Sort-Object -Unique`。

如果出現不想公開的，先到 GitHub 的 Emails 設定，打開「Keep my email addresses private」，就會看到一個不收信的信箱，長得像 `ID+帳號@users.noreply.github.com`。把專案改成用它：

```bash
git config user.email "ID+帳號@users.noreply.github.com"
```

這只影響之後的 commit。前面的，要改寫歷史才會變。

## 改寫歷史，要看推出去了沒有

改寫之後，從那一筆開始，每一筆的編號都會變。

**還沒推出去**，就只是改自己電腦裡的紀錄，影響不大。我那個專案只有 4 筆，改完再建立 GitHub 專案，別人看到的就是乾淨的。

**已經公開了**，就比較麻煩。別人手上可能有舊的版本，要強制推送才能蓋過去。我後來有五個公開的專案也是這樣處理。強制推送會蓋掉遠端的歷史，所以 AI 只準備指令，推送由我自己執行。

不管哪一種，都先備份，改完再比對檔案內容有沒有變：

```bash
git bundle create ../backup.bundle --all
```

這會把整個專案的歷史包成一個檔案，出錯還能救回來。

也要知道它的極限：已經被別人下載，或網路上留下的副本，是收不回來的。

## 從網頁改的，也會漏

那五個專案裡的舊信箱，都是在 GitHub 網頁上直接編輯留下來的。很容易以為只有自己電腦的設定要改，其實網頁也有份，打開剛剛那個設定才會換掉。

同一個頁面還有一個「Block command line pushes that expose my email」，打開之後，推送的內容帶有私人信箱就會被擋。

不過[官方文件](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/blocking-command-line-pushes-that-expose-your-personal-email-address)寫的是檢查**最新的那一筆**。如果舊信箱在比較前面，它不一定會發現。所以公開之前，還是要自己跑一次上面那行。

## 設定檔，哪些該傳

另一個常常猶豫的，是一堆開頭有個點的檔案。我用一個問題來分：這是大家都要照做的，還是只有我自己要用？

| 檔案 | 要不要上傳 |
|---|---|
| `.gitignore`、`.gitattributes` | 要，大家共用的規則 |
| `AGENTS.md`、`CLAUDE.md` | 通常要，給 AI 看的專案說明 |
| `CLAUDE.local.md`、`.claude/settings.local.json` | 不要，個人的設定 |
| `.env`、金鑰、密碼 | 絕對不要 |

給 AI 看的說明檔，公開之後大家也都看得到。裡面如果寫了自己電腦的路徑、還沒公開的計畫，要先拿掉。

## 加進 .gitignore，不等於清掉

`.gitignore` 是「不要追蹤這些檔案」的清單。但是它只管還沒加進去的，[已經在追蹤的不受影響](https://git-scm.com/docs/gitignore)，要另外執行：

```bash
git rm --cached 檔案名稱
```

為了寫這篇試了一次：停止追蹤之後，從舊的 commit 裡，還是可以把整個檔案內容叫出來。

所以如果傳上去的是金鑰，刪檔案沒有用，要先到那個服務的後台作廢，換一把新的。怎麼判斷是不是真的外洩，寫在[另一篇](security-scan-tools.md)。

## 公開之前，照這個順序看一次

1. 用掃描工具找金鑰，連歷史一起掃。
2. 列出所有 commit 的信箱。
3. 看一遍檔案清單，有沒有個人設定混進去。
4. 打開 `README` 和 AI 說明檔，從陌生人的角度讀一次。
5. 都沒問題，才按下公開。

前面三項可以用工具，第四項只能自己讀。如果要公開的只是一部分內容，我會直接做一份新的，不拿原本的專案來改，做法寫在[這一篇](deidentify-notes-before-publishing.md)。
