---
title: 一開 Tailscale DNS，LINE 就不能用：手機裡有兩個 DNS 設定在打架
summary: 手機開了 Tailscale 的 DNS，LINE 就斷線；關掉又打不開自己家裡的網頁。原因是我以前設定的私人 DNS。記錄查詢走了哪條路，以及怎麼兩邊都顧到。
date: 2027-01-02
category: integration
lang: zh
notes:
  - notes/network/Android-私人-DNS-與-Tailscale-DNS-的查詢路徑.md
notes_checked: "6e91cd3"
tags:
  - dns
  - tailscale
  - android
---

# 一開 Tailscale DNS，LINE 就不能用：手機裡有兩個 DNS 設定在打架

> - **問題：**開了 Tailscale DNS，LINE 不能用；不開，又找不到家裡電腦的名稱。
> - **原因：**手機的「私人 DNS」指定了 `dns.google`。
> - **修法：**私人 DNS 改成「自動」，加密交給 Tailscale 後台設定。
> - **判斷方法：**私人 DNS 底下顯示「無法連線」，就是線索。

我在家裡電腦上放了一個自己用的網頁，想用手機打開。手機和電腦用 Tailscale 連成一個私人網路，照理說輸入電腦的名稱就可以了。

結果手機顯示 `DNS_PROBE_FINISHED_NXDOMAIN`，意思是查不到這個名稱。

要查得到，必須打開 Tailscale App 裡的「Use Tailscale DNS」。問題是我以前開過，一開 LINE 就不能用，所以一直關著，平常都用 IP 連。

## 我原本猜錯方向

我以為是 Tailscale 把手機所有的流量都帶走了，一般上網才會壞掉。

其實不是。沒有特別設定「出口節點」的話，只有連到自己那幾台裝置的流量會走 Tailscale，LINE 和 YouTube 還是走原本的網路。

出問題的是更前面的一步：查名稱。

## 線索就在設定畫面上

手機的「更多連線設定」裡，私人 DNS 底下寫著「無法連線」。打開來看，是我以前設定的 `dns.google`：

![Android 的私人 DNS 設定，有停用、自動、指定主機名稱三個選項，目前選的是指定主機名稱，填的是 dns.google](assets/Android-私人-DNS-與-Tailscale-DNS-的查詢路徑/02-私人DNS-三種模式.jpg)

私人 DNS 的用途，是把「查網址」這個動作加密，讓同一個網路的人看不到你在查什麼。當初設定它是好意，但是第三個選項下面有一行字很重要：

> 如您設定的 DNS 提供者無法使用，則手機將完全無法連接至網際網路。

## 兩個設定為什麼不能一起用

| 私人 DNS 的模式 | 手機去問誰 | 和 Tailscale DNS 一起用 |
|---|---|---|
| 停用 | Tailscale 提供的 DNS | 正常 |
| 自動 | 先試加密，不行就改用一般方式，問的一樣是 Tailscale | 正常 |
| 指定 `dns.google` | 跳過 Tailscale，直接問 Google，失敗也不會換別條路 | 不行 |

選了第三種，就算一切順利也沒有用。因為 Google 不會知道我家電腦叫什麼名字，那個名稱只有 Tailscale 查得到。

至於為什麼連 LINE 都一起斷，推測是手機要先查到 `dns.google` 在哪裡，這一步卻要經過 Tailscale，結果卡住了。這一段是從運作方式推出來的，我沒有逐步驗證。

## 怎麼改

1. 到手機的「私人 DNS」，改成「**自動**」。
2. 打開 Tailscale App 的「Use Tailscale DNS」。
3. 到 Tailscale 後台的 DNS 頁，在 Global nameservers 加入 Google 或 Cloudflare。
4. 在同一區打開「Override DNS servers」。

第 3、4 步是為了補回加密。原本是手機自己加密送給 Google，改成自動之後，這件事就交給 Tailscale。[官方文件](https://tailscale.com/docs/reference/dns-in-tailscale)寫到，用 Google 或 Cloudflare 這類公開的 DNS 時，Tailscale 會自動加密。

要注意，後台的設定會影響**所有**裝置，電腦和平板也會一起改用。

## 怎麼確認

在電腦上執行這行，可以看到目前用的是哪些 DNS：

```powershell
tailscale dns status
```

再用手機試三件事：LINE 傳訊息、開一般網站、用名稱開家裡的網頁。行動網路和 Wi-Fi 最好都試一次，因為兩邊的環境不一樣。

我改完之後，LINE 正常，家裡的網頁也打得開了。

## 我學到的事

- **兩個功能單獨看都正常，合在一起才出問題。** 這種時候，先找出它們是不是在管同一件事。
- **以前改過的設定，要記得有改過。** 我一直以為是 Tailscale 的問題，結果是自己以前填的那一行。
- **不要為了能用，就把加密直接關掉。** 先找找看，能不能換一個地方做。
