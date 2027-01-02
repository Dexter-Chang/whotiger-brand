---
title: hook 回傳 1，為什麼沒有擋下來？
summary: 寫腳本時習慣成功回傳 0、失敗回傳 1，但是在 Claude Code 的 hook 裡，回傳 1 不會擋住任何動作。整理三種結束碼的差別、怎麼改成跳出來問我，以及收工檢查怎麼避免無限迴圈。
date: 2027-01-02
category: ai
lang: zh
notes:
  - notes/claude/Claude-Code-hook-結束碼與-Stop-hook-實測.md
notes_checked: "6e91cd3"
tags:
  - claude-code
  - hook
  - automation
---

# hook 回傳 1，為什麼沒有擋下來？

> - **問題：**檢查有跑、也回報失敗了，動作卻照常執行。
> - **原因：**在 hook 裡，回傳 1 只代表「這支腳本出錯了」。
> - **修法：**要擋就回傳 2，要問就回傳 0 再附上 JSON。
> - **確認：**真的觸發一次，不要只看設定有沒有寫。

hook 是時間點一到就會自動執行的腳本，例如 AI 準備執行指令之前、準備收工的時候。我用它來守住一些不想靠 AI 自己記得的規則。

寫的時候很容易掉進一個坑。一般腳本的習慣是成功回傳 0、失敗回傳 1，所以很自然會想：檢查沒過，就回傳 1。結果動作照樣執行。

## 三種結束碼

| 回傳 | Claude Code 怎麼做 |
|---|---|
| 0 | 放行；如果有附上指定格式的 JSON，就照 JSON 做 |
| 2 | 擋下來，並把錯誤訊息交給 AI 看 |
| 1 或其他數字 | 當作 hook 自己出錯，動作照常進行 |

想一下其實合理。回傳 1 很可能只是腳本少裝了套件，如果這樣就把所有動作擋住，會變成什麼都做不了。所以「我要擋」需要一個明確的訊號，就是 2。

（[官方文件](https://code.claude.com/docs/en/hooks)也有例外，例如另外設定了 hook 失敗就要擋。這裡講的是預設情況。）

## 要擋、要問，寫法不同

下面是一個簡單的示範，在 AI 執行指令之前檢查：

```python
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
command = data.get("tool_input", {}).get("command", "")

if "--force" in command:
    print("不允許強制推送", file=sys.stderr)
    sys.exit(2)  # 直接擋下

if "git push" in command:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": "推送前請先確認",
        }
    }, ensure_ascii=False))

sys.exit(0)  # 沒有附 JSON 就是不介入
```

直接擋的時候，原因要寫到 `stderr`，AI 才知道為什麼不行、接下來該怎麼做。

這只是比對文字，換一種寫法就可能漏掉，所以我把它當成多一道防線，不當成絕對的保證。

## 收工時檢查，要小心無限迴圈

有一種 hook 叫 Stop，在 AI 準備結束這一輪時執行。這時候回傳 2 的意思是「還不能收工」，AI 會繼續做。

我拿它來檢查筆記，像是連結壞掉、忘記更新目錄，就請 AI 先修好再結束。

問題是，如果那個錯誤 AI 修不好，就會一直被退回。Claude Code 會在輸入資料裡給一個 `stop_hook_active`，值是 `true` 就代表「已經被退回過了」。我的做法是看到 `true` 就放行，剩下的交給我自己看。

Claude Code 本身也有保險，連續退回 8 次之後就會強制結束。不過中間只要有用到工具，次數就會重新計算，所以還是自己處理比較保險。

另外，我也在退回的訊息裡寫明：如果不是這次造成的錯誤，就不要動手修，告訴我就好。不然它可能會去改別的工作留下的檔案。

## 怎麼確認真的有效

設定檔寫好，不代表真的有在跑。最可靠的方法是故意做一個會被擋的狀況。

我請 AI 放了一份有壞連結的測試筆記，第一次竟然沒有被擋。查了才發現，檢查程式只看 git 已經記錄的檔案，新檔案還沒加進去，它根本沒看到。加進去之後，才順利被退回。後來我把檢查程式改成連新檔案一起看。測完也記得把測試檔清掉，再跑一次，確認會正常放行。

## 我學到的事

- **會不會擋，要看 hook 的規則，不是看腳本的習慣。** 同一支檢查程式，平常執行和登記成 hook，需要的回傳值不同。
- **沒有被擋，有兩種可能。** 一種是沒問題，另一種是根本沒檢查到。
- **一般的腳本 hook 本身不花額度。** 它在自己的電腦上執行，真正會多花的是被退回之後，AI 多做的那一輪。
