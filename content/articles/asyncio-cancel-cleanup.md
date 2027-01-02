---
title: 取消兩次，清理就斷在半路
summary: 按了取消又馬上換頁，程式收到兩次取消，第二次剛好打斷了收尾的工作。用一段可以直接跑的 Python 說明原因，以及為什麼只加 shield 還不夠。
date: 2027-01-03
category: integration
lang: zh
notes:
  - notes/python/asyncio-取消-重複-cancel-會打斷清理流程.md
notes_checked: "22ce930"
tags:
  - python
  - asyncio
  - debugging
---

# 取消兩次，清理就斷在半路

> - **問題：**第二次取消，打斷了第一次取消後的清理。
> - **後果：**程式以為資源空了，外部程式卻不一定結束了。
> - **修法：**清理交給獨立的工作，被取消的人只負責等。
> - **注意：**只加 `shield` 不夠，它不會等清理做完。

我有一個分析圍棋棋譜的專案，網頁送出請求後，後端會啟動一個外部的分析程式，要跑一陣子。使用者等不及，可以按取消。

請 AI 檢查這段程式時，它指出一個問題：如果按了取消，緊接著又換頁，後端會收到**兩次**取消。第二次來的時候，第一次的清理可能還沒做完。

## 取消不是立刻停掉

這個後端用的是 Python 的 `asyncio`，它讓程式在等待的時候先去做別的事。

在 `asyncio` 裡呼叫 `cancel()`，只是送出一個要求。被取消的工作，會在它等待的地方（寫著 `await` 的那一行）收到一個例外，然後有機會先收拾東西再結束。例如關掉外部程式，確認它真的停了。

問題是，「等外部程式停下來」本身也是一個等待。這時候再來一次取消，就會打在清理的半路上。

## 用一小段程式看出差別

這段可以直接存檔執行。`cleanup` 假裝在等外部程式結束：

```python
import asyncio


async def cleanup(log):
    await asyncio.sleep(0.5)  # 假裝在等外部程式結束
    log.append("外部程式結束了")


async def finish(coro):
    task = asyncio.create_task(coro)
    cancelled = False
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            cancelled = True  # 記下來，繼續等
    task.result()
    if cancelled:
        raise asyncio.CancelledError


async def worker(log, mode):
    try:
        await asyncio.sleep(10)  # 假裝在分析
    except asyncio.CancelledError:
        log.append("開始清理")
        if mode == "直接清理":
            await cleanup(log)
        elif mode == "只加 shield":
            await asyncio.shield(cleanup(log))
        else:
            await finish(cleanup(log))
        raise


async def main(mode):
    log = []
    task = asyncio.create_task(worker(log, mode))
    for _ in range(2):  # 取消兩次
        await asyncio.sleep(0.1)
        task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    log.append("釋放資源")
    await asyncio.sleep(1)
    print(mode, "：", " → ".join(log))


for mode in ("直接清理", "只加 shield", "等到做完"):
    asyncio.run(main(mode))
```

用 Python 3.12 跑出來的結果：

```text
直接清理 ： 開始清理 → 釋放資源
只加 shield ： 開始清理 → 釋放資源 → 外部程式結束了
等到做完 ： 開始清理 → 外部程式結束了 → 釋放資源
```

- **直接清理**：第二次取消把清理打斷了，「外部程式結束了」從頭到尾沒有出現。
- **只加 `shield`**：清理有做完，但是順序不對。資源先放掉了，外部程式才結束。
- **等到做完**：順序才是對的。

`shield` 的作用是保護裡面的工作不被取消，但是[外面等它的人還是會收到取消](https://docs.python.org/3/library/asyncio-task.html#shielding-from-cancellation)，不會留下來等。所以要再加一個迴圈：收到取消就記下來，回頭繼續等，等清理真的結束，再把取消傳出去。

## 為什麼順序很重要

我的後端一次只讓一個分析進來，做完才放下一個。如果清理還沒做完就說「空了」，下一個分析會馬上進來，這時候舊的分析程式可能還在跑。

而且這種錯很難碰到。兩次取消如果緊接著送出，中間沒有讓工作跑到，會合併成一次，清理反而正常。要剛好在「清理進行中」來第二次才會出事。

所以不能只用手按按看。測試是故意讓外部程式卡在「正要結束」的那一刻，再送出第二次取消，才穩定重現，修好之後也用同一個測試確認。

## 修的時候還改了兩個地方

- **不要先把紀錄清掉。** 原本一開始清理，就把「正在跑的是哪個程式」設成空的。一旦半路斷掉，連要去關誰都不知道。改成確認結束之後才清掉。
- **重複取消要無害。** 已經在取消中的工作，再收到一次，就只等結果，不再送第二次。

還有一件要留意的事：上面的迴圈會一直等到清理結束。如果清理本身可能卡住，裡面要有時間上限，例如等 3 秒還沒停就強制結束，不然換成整個程式卡在那裡。

我從這次學到的是，收尾的工作也會被打斷。看到「取消」這兩個字，可能要多想一步：如果有人連按兩次呢？
