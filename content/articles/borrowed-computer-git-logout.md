---
title: 在借來的電腦上寫程式，下課前要清掉什麼
summary: 在教室的電腦寫程式，想帶回家繼續做，用 GitHub 很方便，但是登入之後會留在那台電腦裡。整理從第一次上傳到離開前的順序，還有為什麼登出之後要再檢查一次。
date: 2027-01-03
category: security
lang: zh
notes:
  - notes/git/借用電腦與新-GitHub-帳號-空-repo-先-push-回家-pull-的流程.md
notes_checked: "139e459"
tags:
  - git
  - github
  - privacy
---

# 在借來的電腦上寫程式，下課前要清掉什麼

> - **順序：**開始前先下載，離開前先上傳。
> - **第一次存檔前：**先設好不公開的信箱。
> - **離開前：**登出、清掉憑證，再檢查一次。
> - **只在這個專案設定：**不要動到那台電腦的全域設定。

在教室的電腦寫程式，回家想繼續做，最方便的是放到 GitHub 上，兩邊輪流更新。

只是那台電腦不是我的，下一堂課會有別人坐在那裡。東西帶得走很重要，登入過的痕跡留不留在那裡，也很重要。

這份流程是上課之前先整理的，查的是官方文件，我還沒有在教室實際走過一次。

## 第一次：教室先上傳，家裡再下載

先在 GitHub 建一個**空的、私人的**專案，README 那些選項都不要勾。因為勾了，GitHub 那邊就先有一筆紀錄，教室的電腦第一次上傳會被拒絕。

然後在教室的電腦：

```powershell
git init -b main
git config user.name "顯示名稱"
git config user.email "ID+帳號@users.noreply.github.com"
git add -A
git commit -m "第 1 堂課"
git remote add origin https://github.com/帳號/專案名稱.git
git push -u origin main
```

回到家，第一次是下載：

```powershell
git clone https://github.com/帳號/專案名稱.git
```

之後兩邊都一樣：**開始前先 `git pull`，離開前先 `git push`。** 忘記上傳就回家，那天寫的就只能等下次上課了。

## 信箱要在第一次存檔之前設好

每一次 commit（存檔紀錄）都會寫上作者的信箱。GitHub 有提供一個不會收信的信箱，在帳號設定的 Emails 頁面可以找到，用它就不會露出自己的。

要先設，是因為改設定只影響之後的紀錄，前面已經存的不會跟著變。

上面的指令沒有加 `--global`，是故意的。這樣只有這個專案會用這個名字和信箱，不會改到那台電腦的設定，也不會讓下一個人的作業掛上我的名字。

## 離開之前，要清掉三樣東西

**一、GitHub 的登入。** 上傳時會跳出瀏覽器登入，登入資料會記在電腦裡，這樣下次才不用再打一次。自己的電腦很方便，別人的電腦就要清掉。

如果有裝 GitHub 的命令列工具，執行：

```powershell
gh auth logout
```

沒有裝的話，用 Git 附的認證管理工具。先看有哪些帳號，再登出：

```powershell
git credential-manager github list
git credential-manager github logout 帳號
```

**二、瀏覽器的登入。** 上面的指令只清掉 git 用的，瀏覽器裡的 GitHub 還是登入的，要自己按登出。一開始就用無痕視窗，會更省事。

**三、專案資料夾。** 先確認已經上傳，到 GitHub 網頁上看得到最新的內容，再刪掉資料夾，也清掉資源回收筒。

## 登出之後，再看一次

`gh auth logout` 現在除了清掉電腦裡的登入，也會到 GitHub 把那組授權作廢。

但是[官方文件](https://cli.github.com/manual/gh_auth_logout)也寫了，如果作廢失敗，例如剛好網路斷了，它會**保留**電腦裡的登入，讓你可以再試一次。也就是說，指令打了，不代表登出了。

所以最後再確認：

```powershell
gh auth status
git credential-manager github list
```

兩個都看不到自己的帳號，才算清乾淨。也可以打開 Windows 的「認證管理員」，看有沒有 `github.com` 的項目。

真的忘了，回家還可以補救：到 GitHub 的設定裡，把不認得的登入裝置和授權的應用程式撤掉。

## 有沒有更簡單的做法

那台電腦如果沒有裝 git，就不用硬裝。GitHub 網頁上可以直接上傳檔案，用無痕視窗登入，傳完關掉就好。少了每一次修改的紀錄，但是留下的東西也最少。

## 另外開一個帳號嗎

如果不想讓課堂作業和平常的專案混在一起，也可以考慮另外開一個帳號。我整理這份流程的時候，也是照這個方向想的。

不過家裡的電腦如果已經登入原本的帳號，上傳時可能會帶錯。可以把帳號寫進專案的網址，讓它知道要用哪一個：

```powershell
git remote set-url origin https://帳號@github.com/帳號/專案名稱.git
```

在別人的電腦上，我會提醒自己一件事：關掉視窗，不等於登出。
