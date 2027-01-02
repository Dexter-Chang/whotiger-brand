---
title: 一個人開發，為什麼還要對自己開 PR
summary: PR 是請別人看過再合併，但是專案只有我一個人，要請誰看？和 AI 一起做的時候，它剛好是一個停下來看的地方：改了什麼，一次看完，再決定要不要放進去。也整理了擋不住的地方，還有免費帳號的限制。
date: 2027-01-03
category: ai
lang: zh
notes:
  - notes/git/GitHub-PR-流程-模板-squash-與-pre-push-hook.md
notes_checked: "139e459"
tags:
  - git
  - github
  - claude-code
---

# 一個人開發，為什麼還要對自己開 PR

> - **PR 是什麼：**提議把一份修改，合併到正式的版本。
> - **一個人也有用：**合併之前，有一個停下來看的地方。
> - **和 AI 一起做更需要：**它改、我看，同意了才放進去。
> - **要知道：**本機的攔截只是防手滑，擋不住故意的。

PR（Pull Request）原本是給團隊用的：我改好了，請你看過，沒問題再合併。

那專案只有我一個人，要請誰看？聽起來有點多餘。

## 因為改東西的不只有我

我有五個公開的示範專案，想把說明文件改成中英文兩個版本。這件事是 AI 做的，它在每個專案各開了一個 PR。

這樣正式的版本都還沒有動。我同意之後，再確認沒有衝突、內容和剛才看的是同一版，才合併進去。

如果它直接改在正式版本上，我就要事後才去找到底改了哪裡。

所以對我來說，PR 不是請別人看，是給自己一個停下來的地方。之後想知道「當初為什麼這樣改」，也可以回去翻。

還沒做完的，可以先開成草稿（Draft）。草稿不能合併，就不怕按錯。

## 只看這次改了什麼

不一定要到網頁上看，在自己電腦也可以：

```bash
git diff main...分支名稱
```

中間是三個點。意思是從分支分出去的那一刻開始算，只看分支自己改的內容。

寫成兩個點就不一樣了。如果分支開著的時候，正式版本也有新的修改，兩個點會把那些也一起列出來，看起來就像分支把東西刪掉了。

為了寫這篇，用一個測試專案試過：分支只新增了一個檔案，三個點就只列出那一個；兩個點多列了一個「被刪掉」的檔案，其實根本沒有人刪它。

## 合併的時候，壓成一筆

做到一半的紀錄，常常是「修一下」「再修一下」。Squash merge 會把整個 PR 壓成一筆，正式版本的歷史就乾淨很多。

要注意的是，合併完就換一個新的分支。[GitHub 的文件](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/about-pull-request-merges)有提醒，壓成一筆之後繼續用同一個分支，可能會把合併過的內容又帶進來，一直衝突。

還有一個很容易忘的：網頁上合併完，自己電腦的還是舊的，記得先 `git pull`。

## 免費帳號，私人專案沒有保護

GitHub 可以設定「不准直接推到正式分支」，一定要走 PR。但是[免費帳號只有公開的專案能用](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)，私人專案要付費方案才有。

沒有的話，可以在自己電腦放一個 pre-push hook，就是推送之前會自動跑的小程式，發現是要推到正式分支就擋下來：

```sh
#!/bin/sh
while read local_ref local_sha remote_ref remote_sha; do
  if [ "$remote_ref" = "refs/heads/main" ]; then
    echo "不要直接推到 main，請開 PR" >&2
    exit 1
  fi
done
exit 0
```

存成專案裡的 `.git/hooks/pre-push`。Mac 和 Linux 還要用 `chmod +x` 讓它可以執行。

我另一個規定完全不上傳的專案也有放，那個更簡單，不管推到哪裡都擋。

## 它只能防手滑

這種攔截有三個洞，要先知道：

- 指令加上 `--no-verify` 就會跳過，攔截的程式根本不會跑。
- 它只在這台電腦有效，換一台重新下載專案，就沒有了。
- 它擋的是推送，不會幫你看內容對不對。

實際試過，同一個推送，第一次被擋下來，加上 `--no-verify` 就過了。

所以它適合拿來提醒自己。如果要防的是 AI 自己加上那個參數，就要在 AI 工具的[權限規則](ai-permission-deny-ask-allow.md)那邊擋。

## 不是每次都要開

小地方的修改，我還是會直接放進正式版本，不會每次都開 PR。

要不要開，可以這樣分：改很多檔案、AI 一次做完的、改錯會很麻煩的，就開一個。錯字這種，就不用了。

重點不是流程有沒有走完，是合併之前，到底有沒有看過。
