---
title: 工具回傳空的，請求其實已經送出去了
summary: 我只同意 AI 送一次請求，工具卻回傳一個空的結果。看起來像沒成功，其實請求早就送出去了。記錄原因、怎麼用瀏覽器自己的紀錄確認，以及重試之前要先做什麼。
date: 2027-01-02
category: integration
lang: zh
notes:
  - notes/browser/Claude-in-Chrome-javascript_tool-非同步結果與確認請求是否送出.md
notes_checked: "5205d85"
tags:
  - claude-in-chrome
  - javascript
  - debugging
---

# 工具回傳空的，請求其實已經送出去了

> - **問題：**AI 在網頁上送出請求，工具只回傳 `{}`。
> - **原因：**工具沒有等結果回來，但是請求已經送出。
> - **修法：**把 `await` 寫在最外層，讓工具等它做完。
> - **提醒：**沒拿到結果，不等於沒送出。重試前先查紀錄。

有一次我想確認一個網站回傳的資料裡，有沒有我要的欄位。AI 用 Claude in Chrome（讓 Claude 操作瀏覽器的外掛）去查，事先講好只送一次請求，我也同意了。

結果工具回傳的是 `{}`，一個空的東西。

## 看起來像失敗，其實成功了

第一個反應可能是：沒成功，那再試一次。

但是查了之後發現，請求已經送出去，網站也正常回應了，只是內容沒有傳回來。那一次就這樣浪費掉，AI 只好再來問我能不能多送一次。

## 為什麼會這樣

問題在程式的寫法。AI 把整段程式包成一個「非同步函式」，也就是不用等它做完、可以先去做別的事的函式：

```js
// 拿不到結果的寫法
(async () => {
  const r = await fetch('/api/data');
  return await r.json();
})()
```

這段執行的當下，得到的不是資料，而是一張「之後會給你結果」的號碼牌，在 JavaScript 裡叫做 Promise。工具沒有等叫號，直接把號碼牌交回來，顯示出來就是 `{}`。

可是 `fetch`（送出請求的指令）在拿到號碼牌之前就已經執行了。所以才會變成請求送了，結果卻不見。

不是每個工具都這樣。2027 年 1 月再測一次，Claude in Chrome 還是回傳 `{}`，Claude 桌面 App 內建的瀏覽器就會等結果。

改成把 `await`（等它做完）放在最外層就好：

```js
// 工具會等它做完
const r = await fetch('/api/data');
const data = await r.json();
JSON.stringify(Object.keys(data))
```

最後一行只列出欄位名稱，因為這次要確認的就是有沒有那個欄位，不用把整包資料都搬回來。

## 怎麼確認到底有沒有送出去

瀏覽器會幫頁面發出的請求留下紀錄，叫做 Resource Timing（資源計時）。讀這份紀錄，不會再送出新的請求：

```js
JSON.stringify(performance.getEntriesByType('resource')
  .filter(e => e.name.includes('/api/data'))
  .map(e => ({ status: e.responseStatus, size: e.transferSize })))
```

這次（2026 年 12 月）查到的狀態是 200，也有傳輸的大小，就可以確定請求真的送出去了。

有一個地方要注意：大小是 0，不一定代表沒送。資料如果是從瀏覽器的暫存拿的，會是 0；請求送到別的網域，對方又沒有開放這項資訊，[也會是 0](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming/transferSize)。所以這個方法比較適合查同一個網站的請求。

## 重試之前，可以先找找暫存

想拿回剛才的內容，又不想再送一次，可以請瀏覽器只找暫存：

```js
await fetch('/api/data', { cache: 'only-if-cached', mode: 'same-origin' })
```

暫存裡有就拿得到，沒有就會失敗，但是不會連到網路。這次那個網站的資料沒有留在暫存，所以沒有成功，不過至少確定沒有多送。

## 這件事讓我注意到的

- **「沒拿到結果」和「沒有執行」是兩件事。** 如果那是送出訂單或寄信，直接重試就會變成兩次。
- **只能做一次的事，先用沒有影響的對象試寫法。** 例如先讀一個自己的測試頁，確認結果拿得回來，再送真正的那一次。
- **請 AI 如實回報。** 「請求已送出，但內容遺失」比一句「失敗了」有用得多，我才能決定要不要再送。

之後看到空的結果，要不要考慮先問一句：它是沒做，還是做了沒告訴我？
