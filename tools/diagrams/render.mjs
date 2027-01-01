// 把 Mermaid 原始碼轉成 SVG，由 build.py 呼叫。
// 標準輸入：JSON 字串陣列（每張圖的原始碼）
// 標準輸出：同順序的 JSON 陣列，每項是 { svg, width } 或 { error }
import { createMermaid } from "mermaid";

// 橫向圖超過這個寬度（px）就改成由上往下排，手機才看得清楚
const MAX_HORIZONTAL = 300;
const HORIZONTAL = /^(\s*(?:flowchart|graph)\s+)(?:LR|RL)\b/m;

const mermaid = createMermaid();
mermaid.initialize({
  deterministic: true,
  theme: "base", // 顏色全部由網站的 style.css 決定，深色模式才會跟著變
  securityLevel: "strict",
  fontSize: 16,
  flowchart: { wrappingWidth: 180, nodeSpacing: 24, rankSpacing: 36 },
});

const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);
const sources = JSON.parse(Buffer.concat(chunks).toString("utf8"));

const results = [];
for (const source of sources) {
  // id 只在同一頁內要唯一；用序號會讓新增一張圖就改動所有頁面，所以先放佔位字，由 build.py 換掉
  const id = "DIAGRAM-ID";
  try {
    let drawn = await mermaid.render(id, source);
    if (drawn.width > MAX_HORIZONTAL && HORIZONTAL.test(source)) {
      const vertical = await mermaid.render(id, source.replace(HORIZONTAL, "$1TD"));
      if (vertical.width < drawn.width) drawn = vertical;
    }
    results.push({ svg: drawn.svg, width: drawn.width });
  } catch (error) {
    results.push({ error: String(error.message).split("\n")[0] });
  }
}
process.stdout.write(JSON.stringify(results));
