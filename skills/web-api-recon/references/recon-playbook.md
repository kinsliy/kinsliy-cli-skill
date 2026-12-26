# 抓包与重放手册（ego-browser）

> 先跑 `ego-browser skill` 确认当前版本的 API；下面是实战验证过的片段。
> 脚本里**读不到环境变量**，所有输入（URL、token、路径）都要直接写进脚本文本。
> 脚本是 ES module，内置模块用 `await import("node:fs/promises")`。

## 1. 打开空间 / 回到之前的空间

```bash
ego-browser nodejs <<'EOF'
const NAME = "recon-example-home";
const entry = (await listTaskSpaces()).find((s) => s.name === NAME);
const task = !entry
  ? await createTaskSpace(NAME)
  : entry.ownership === "user"
    ? await claimTaskSpace(NAME)
    : entry.ownership === "agentDelegatedToUser"
      ? await takeOverTaskSpace(NAME)
      : await useTaskSpace(NAME);
const page = task.page("p1");
await page.goto("https://example.com/backend/home");
console.log(await page.url(), "|", await page.title());
console.log((await page.evaluate(() => (document.body.innerText || "").replace(/\s+/g, " ").slice(0, 800))));
EOF
```

- 一个目标一个空间；空间名带站点和目的，便于后续轮次找回。
- `page.waitForTimeout(ms)` 在 API 表里存在，但能等具体条件时优先 `waitForFunction` / `waitForSelector`。

## 2. 枚举页面注入的全局数据（SSR）

```js
const out = await page.evaluate(() => {
  const pick = {};
  const g = window;
  const keys = Object.keys(g).filter((k) => /stat|data|wx|info|__|config|user/i.test(k)).slice(0, 60);
  for (const k of keys) {
    try {
      const v = g[k];
      if (v && typeof v === "object") pick[k] = Object.keys(v).slice(0, 60);
      else pick[k] = typeof v;
    } catch {}
  }
  return pick;
});
console.log(JSON.stringify(out, null, 1));
```
找到 JS 全局后按路径取字段：
```js
const v = await page.evaluate(() => {
  const d = (window.wx && window.wx.cgiData) || {};
  return {
    fans: d.total_friend_cnt,
    reads: d.yesterdaySummary && d.yesterdaySummary.pv,
    account: d.nick_name,
  };
});
```

## 3. 抓 XHR/Fetch 响应

```js
await page.cdp("Network.enable");
await page.events();                    // 清空历史事件
await page.goto("https://example.com/backend/analysis?date=2026-12-25");
await page.waitForTimeout(4500);        // 等 XHR 落地
const evs = await page.events();
const resp = evs.filter((e) => e.method === "Network.responseReceived");
const xhr = resp.filter((e) => {
  const u = e.params.response.url;
  const mime = e.params.response.mimeType || "";
  return !/\.(js|css|png|jpg|jpeg|gif|svg|woff2?|ico)(\?|$)/.test(u) &&
    (/json/i.test(mime) || e.params.type === "XHR" || e.params.type === "Fetch");
});
for (const e of xhr) {
  console.log("\n===", e.params.response.status, e.params.response.url);
  try {
    const b = await page.cdp("Network.getResponseBody", { requestId: e.params.requestId });
    console.log("BASE64?", b.base64Encoded, "BODY:", String(b.body).slice(0, 2500));
  } catch (err) {
    console.log("body err", String(err));
  }
}
```
- 关键：`requestId` 必须来自同一次 `responseReceived` 事件；响应体可能 base64 编码。
- 要拿 POST 参数：在 `Network.requestWillBeSent` 事件里读 `e.params.request.postData`。

## 4. 在页面内重放 / 删参验证

```js
// 页面内 fetch：继承 cookie / 同源
const r = await page.fetch(
  "https://example.com/api/stats?begin=2026-12-25&end=2026-12-25&token=XXXX&f=json&ajax=1",
);
console.log(r.status, String(r.body).slice(0, 1200));
```
一次性批量测多组参数（注意别高频打生产接口，2–4 次就够）：
```js
const out = await page.evaluate(async () => {
  const base = "/api/stats";
  const queries = [
    "?begin=2026-12-25&end=2026-12-25&token=XXXX&f=json&ajax=1",            // 精简
    "?begin=2026-12-25&end=2026-12-25&token=XXXX&f=json&ajax=1&fingerprint=0000", // 带 fingerprint
  ];
  const res = [];
  for (const q of queries) {
    const r = await fetch(base + q, { credentials: "include" });
    const t = await r.text();
    res.push({ q, status: r.status, head: t.slice(0, 200) });
  }
  return res;
});
console.log(JSON.stringify(out, null, 1));
```

## 5. 把响应结构压成可读摘要（避免刷屏）

```js
function summarize(j, depth = 0) {
  if (depth > 3) return "…";
  if (Array.isArray(j)) return `[arr ${j.length}] ${JSON.stringify(j.slice(0, 2)).slice(0, 300)}`;
  if (j && typeof j === "object") {
    const o = {};
    for (const [k, v] of Object.entries(j)) {
      if (typeof v === "string" && v.length > 200) o[k] = `<str ${v.length}>`;
      else if (v && typeof v === "object") o[k] = summarize(v, depth + 1);
      else o[k] = v;
    }
    return o;
  }
  return j;
}
```
（实际使用时放在 `page.evaluate` 里，或把响应文本取回 Node 侧再解析。）

## 6. 多账号类型：先问「这个登录态下有什么账号」

```js
const r = await page.fetch("https://example.com/backend/switchacct?action=get_acct_list&token=XXXX&f=json&ajax=1");
console.log(String(r.body).slice(0, 2000));
```
- 看返回里有哪些数组（如 `biz_list` / `wxa_list`）与 `acct_type`；不同类型 → 不同入口、不同 token、不同接口。
- 切换账号一般也是 POST 表单接口（带 `username` 等标识）；先抓到真实请求再判断能否用接口完成。

## 7. 找接口的三条兜底路径

1. **子页面抓包**：首页数字常是 SSR；统计/分析/列表页才会带日期参数发 XHR。
2. **切换筛选项**：点日期范围、切 tab、翻页，都会触发目标查询接口，此时抓包最准。
3. **读前端 JS**：`page.evaluate(() => [...document.scripts].map(s => s.src))` 拿到脚本 URL，再用 Node fetch 取回文本 grep 接口路径关键词（纯读公开静态资源，不逆向签名）。

## 8. 常见失败与处理

| 现象 | 处理 |
| --- | --- |
| 抓不到 XHR | 页面数据来自首屏 SSR；改在联表/日期筛选后重抓，或直接找页面里的查询按钮点一下再抓 |
| 响应体取不到（body err） | 事件与 requestId 不匹配，或响应已释放；重新录制一次，只取最近几秒的响应 |
| 重放返回跳登录页 / HTML | 少了登录态：用 `page.fetch` 而非 Node fetch；或登录已失效，请用户重新登录 |
| 返回 `ret != 0` | 记录 `ret` 与 `err_msg`，不要循环重试；判断是参数不对、无权限、还是风控 |
| 删掉参数返回错误 | 说明参数是必需的；逐个加回定位最小必需集；仍不确定的字段记录在契约里 |
| 接口数据与页面数字不符 | 检查时区/日期窗口（昨日按北京时间）、缓存延迟、指标口径（uv vs pv）|
| 需要登录/扫码 | `await task.handOff()` 交还用户操作，说明要做什么；用户完成后再 `takeOverTaskSpace` 继续 |
