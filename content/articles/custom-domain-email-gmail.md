---
title: 用自己的網域收信和寄信，不用另外買信箱
summary: 只有網域和一個 Gmail，也能用自己網域的地址收寄信。收信靠 Cloudflare 轉寄，寄信靠 Resend，兩邊要分開設定，順序也不能反過來。
date: 2027-01-02
category: integration
lang: zh
notes:
  - notes/network/Cloudflare-Email-Routing-用網域設轉寄信箱.md
  - notes/network/用-Gmail-以自己網域寄信-Resend-SMTP-與-Cloudflare-收信.md
notes_checked: "22ce930"
tags:
  - email
  - cloudflare
  - resend
---

# 用自己的網域收信和寄信，不用另外買信箱

> - **收信：**Cloudflare 把寄到網域的信，轉到我的 Gmail。
> - **寄信：**Gmail 透過 Resend，用網域的地址寄出去。
> - **順序：**先弄好收信，才收得到 Gmail 的確認信。
> - **費用：**少量使用，免費額度就夠。

我有自己的網域，但是還沒有正式的品牌信箱，只有個人用的 Gmail。如果直接把 Gmail 放在網站上，等於把私人信箱公開給所有人，也容易被程式抓去寄垃圾信。

所以我想先找有免費額度的做法，不急著買企業信箱。

## 收信和寄信是兩件事

我一開始還以為 Resend 是 Gmail 的功能，查了才知道是另一家公司。弄懂之後其實很單純：

| | 誰負責 | 做什麼 |
|---|---|---|
| 收信 | Cloudflare Email Routing | 收到信之後，轉到指定的信箱 |
| 寄信 | Resend | 替你的網域把信寄出去 |
| 平常操作 | Gmail | 照原本的方式看信、寫信 |

Cloudflare 那邊不會存信，它只是轉手。哪天地址被垃圾信盯上，刪掉規則、換一個地址就好，Gmail 不會受影響。

## 第一步：收信

前提是網域的 DNS 已經放在 Cloudflare。

1. 在後台找到 Email Routing，加入網域，它會自動補上需要的 DNS 紀錄。
2. 填要收信的 Gmail，再到信箱點確認連結。
3. 建一條規則，例如寄到 `you@example.com` 的信，轉到剛剛的 Gmail。
4. 用**另一個**信箱寄一封測試。用同一個 Gmail 寄給自己，[官方說](https://developers.cloudflare.com/email-service/get-started/route-emails/)有些信箱會把它丟掉。

網域如果已經有別家的信箱服務，這裡會出現錯誤，要先照官方的搬家步驟做，不要直接刪掉舊紀錄。

還有一個選項叫 Catch-all，意思是亂打的地址也全部收進來。先不要開比較好，不然垃圾信會變多。

## 第二步：寄信

1. 在 Resend 加入網域，照畫面把 DNS 紀錄加到 Cloudflare。CNAME 那幾筆，旁邊的雲朵要是灰色，不然驗證不會過。
2. 等狀態變成 Verified。
3. 建一把 API key，權限選只能寄信，範圍選這個網域。
4. 到 Gmail 的「設定 → 帳戶和匯入」，新增另一個電子郵件地址，填這些資料：

```text
SMTP 伺服器：smtp.resend.com
通訊埠：465（SSL）
使用者名稱：resend
密碼：剛剛建立的 API key
```

5. Gmail 會寄一封確認信到新地址，點連結就完成。

第 5 步就是為什麼要先弄收信。確認信是寄到 `you@example.com`，還沒有設轉寄的話，那封信你收不到。

## 我卡住的地方

建 API key 的時候，範圍只能選「所有網域」，找不到我的網域。原因是驗證還沒有通過，等它變成 Verified，選單裡就出現了。

API key 只會顯示一次，要直接存進密碼管理工具，不要貼到聊天或筆記裡。

## 為什麼不直接用 Gmail 寄

Gmail 也可以用自己的伺服器，寄出別的地址的信，不用多註冊一個服務。

但是 [Google 的說明](https://support.google.com/mail/answer/22370?hl=zh-Hant)提到，對方用 Outlook 之類的信箱時，可能會看到「由某某 Gmail 代表寄出」，原本的信箱還是露出來了。Resend 是用網域的名義寄，又有免費額度，所以我選它。

Resend 的免費方案是每個月 3,000 封、每天 100 封，可以放 3 個網域。一般回信很夠，要大量寄信就不適合了。這是 2027 年 1 月 2 日查到的數字。Cloudflare 的轉寄，我在設定過程中沒有被要求付費。

## Gmail 的變動有沒有影響

Gmail 已經公告，用 POP 去抓其他信箱的功能只支援到 2027 年 1 月。看到消息很容易以為這個做法也不能用了。

這裡沒有用到 POP。收信是 Cloudflare 主動轉過來，寄信走的是另一個功能，[官方說明頁](https://support.google.com/mail/answer/16604719?hl=zh-Hant)列出的停用項目裡也沒有它。

## 設定完，再確認三件事

我設定好之後實際寄過信，確認正常。你照著做的話，可以檢查這三項：

- **寄一封到另一個信箱。** 在 Gmail 打開「顯示原始郵件」，看 SPF、DKIM、DMARC 是不是 PASS。這三個都是用來證明信真的來自你的網域。
- **看 Resend 的紀錄。** 有出現那封信，才代表真的是從它寄出去的。
- **檢查回信地址。** 預設回信會用原本的 Gmail，要改成「使用收件地址回覆」。

第三項最容易忘。對方寄到新地址，你一按回覆，又用私人信箱寄出去，前面就白忙了。
