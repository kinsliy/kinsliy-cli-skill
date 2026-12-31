---
name: web-api-recon
description: 用 ego-browser（ego lite）在用户已登录的网页后台里抓包、定位真正的 JSON 数据接口、核实参数与字段口径，并把结论沉淀成接口契约与可复用 CLI/脚本。当用户说“去网站摸一下这个接口”“看看这个页面数据从哪来的”“抓包看下后台调了哪些接口”“把这个后台数据封装成 CLI/命令”“不要解析页面，全部改成接口取数”“逆向一下这个网站的数据接口”，或给出一个后台链接要求取某些指标时使用。适用于「已登录网页后台 → 找接口 → 抽字段 → 封装命令」的通用链路，不绑定特定站点。
metadata:
  version: "1.0.0"
  date: "2026-12-26"
  agent_created: true
---

# web-api-recon — 后台接口勘察与封装

把「人在浏览器里点点点才看得到的数据」变成「可复用的接口契约 + CLI 命令」。
核心原则：**先用真实浏览器把接口和字段摸清楚、写成契约，跟用户对齐后再写业务代码**；全程只读、克制请求、不碰风控红线。

## 适用与边界

- 适用：用户提供某个已登录后台的 URL，或要求把某站点运营数据封成 CLI / 脚本 / 定时任务。
- 前提：用 **ego-browser** 复用用户自己已登录的 ego lite profile；不索取密码、不导出 cookie、不导入用户日常 Chrome 的 cookie 库。
- 不做：逆向签名/设备指纹/滑块、绕过验证码、批量多账号刷接口、任何写操作（发布/删除/提交）——除非用户单独明确要求并确认。

## 工作流（按顺序执行）

### 0. 先对齐范围，别急着写业务代码
- 确认：目标站点、要取的指标（如粉丝数/昨日阅读/UV）、期望交付形态（CLI 命令 / 接口契约 / 脚本）。
- 本轮产出是「勘察结论 + 方案」；写代码必须等用户拍板（命令名、子命令、认证方式、做什么不做什么）。
- 教训：用户说“对齐方案”时，只做调研和方案，不要先动手建文件。

### 1. 打开会话，先读工具用法
- 每次开工先跑 `ego-browser skill` 拿当前版本用法（不要凭记忆，也不要假设有 Playwright 的 `locator()/context()`）。
- 一个目标一个 task space：`createTaskSpace("<站点>-<目标>")`；后续轮次用 `useTaskSpace("同名")` 续上。
- 先看页面：`page.goto(url)` → `page.title()` / `page.url()` → `page.evaluate()` 取 `document.body.innerText` 片段，确认已登录且看得到目标数字。

### 2. 判断数据来源：SSR 全局变量 还是 XHR 接口
- **SSR/内联数据**：在 `page.evaluate` 里枚举 `window` 上可疑全局（`wx`、`__INITIAL_STATE__`、`cgiData` 等）并浅打印键与关键字段。这类数据首屏 HTML 里就有，但字段口径仍是服务端算的；能直接拿到也先记成「首屏注入数据」，需要时再找对应的 JSON 接口。
- **XHR/Fetch 接口**（首选）：开 `Network` 域抓包，见下一步。
- 技巧：首屏数字通常由 SSR 给，**真正可复用的查询接口往往在「数据分析 / 统计 / 列表」子页面**，那里会带日期范围参数。首页找不到接口时，去这些子页面再抓一次。

### 3. 抓包定位接口
在脚本里：
```js
await page.cdp("Network.enable");
await page.events();                  // 清空已缓存的网络事件
await page.goto(targetUrl);           // 或 page.reload() / 点击切换 tab 触发查询
await page.waitForTimeout(4000);      // 等 XHR 落地；能等具体条件就用 waitForFunction
const evs = await page.events();
```
- 从 `Network.requestWillBeSent` 取 URL/method/postData，从 `Network.responseReceived` 取 status/mimeType；过滤掉 `.js/.css/图片/字体/埋点`，只留 XHR/Fetch 或 `application/json`。
- 响应体：`await page.cdp("Network.getResponseBody", { requestId })`，`requestId` 必须取自对应 `responseReceived.params.requestId`；注意 `base64Encoded`。
- 只看到「页面级 URL + 大量参数」时，挑一个接口的完整请求（含 postData）作为候选，下一步再做简化验证。
- 已备好脚本：`python3 scripts/capture_xhr.py --task <space> --url <url> --match '<regex>'`，会列出命中的接口并把响应体存到 `/tmp/recon/` 便于细看。

### 4. 验证「必要参数」与请求方式
- 用**页面上下文**重放：`page.fetch(url, { method, headers, body })`（同源自动带 cookie，与页面同源语义一致）。不要用 Node 的 fetch 代替——没有登录态。
- 逐项删参数验证：
  - `fingerprint`、`scene`、`uin`、`pass_ticket` 等常是可选的——去掉仍返回正常业务数据时**就不要带**，少一个参数就少一层风控面。
  - 只保留真正必需项（如 `token`、日期、`f=json`、`ajax=1`），拿到 `ret=0` / 200 且字段非空才算通过。
- 关心的字段必须与**页面显示值逐一核对**（例：页面写「总用户数 2」而接口 `cumulate_user=2`），确认不是缓存值或估算值。
- 明确时间口径：业务时区（如北京时间）、时间参数是日期字符串还是秒/毫秒时间戳、窗口是闭区间还是开区间。
- 可复用 `python3 scripts/replay.py --task <space> --url '<url>' --method GET --data 'a=1&b=2'` 做上述删参重放。

### 5. 多账号类型 / 多身份要先探清
- 同一登录态可能同时挂着多类账号（如公众号 + 小程序），类型不同 → 入口不同（**token 也不同**）、接口不同、指标口径不同。
- 先找账号列表/切换接口（如 `switchacct?action=get_acct_list`），确认 `acct_type`、账号标识；实现时按类型隔离会话与命令，不要混用。

### 6. 落成字段契约（写进项目内的 reference 文件）
按 `references/contract-template.md` 记录，至少包含：
- 接口清单表：用途 / URL / 方法 / 必要参数 / 字段路径 / 实测样例值 / 口径 / 失败信号（`ret!=0`、跳登录、验证页）。
- 敏感字段清单：`token`、`ticket`、`uin`、`pass_ticket` 等——明确「原始响应不落盘、不输出」。
- 每个指标的口径定义与数据日期算法。
- 接口拿不到的指标要明说「拿不到」，不要用页面解析冒充接口结果。

### 7. 用户拍板后再封装 CLI/脚本
- 封装规范见 `references/contract-template.md` 的「CLI 封装约定」小节：JSON 信封、退出码、缓存 TTL、`--force` 最小间隔、会话文件权限 0600、错误码 `NEED_LOGIN` / `RISK_BLOCKED`。
- 写代码顺序建议：共享层（会话/接口调用/错误映射）→ 平台模块 → CLI 命令与帮助 → `doctor` / 补全。

### 8. 收尾
- 结束勘察：`await task.finish({ keep: [] })`（不要把用户的 Page 关掉；需要用户继续看的才 `keep`）。
- 中间用来分析的响应体放 `/tmp/recon/`，涉及凭证的立即删除；不要把原始响应提交进仓库。

## 变体：kinsliy-cli 会话侦察 + OpenCode 实现

适用场景：没有 ego-browser task space（如云环境、无头会话），或要为新平台从零摸清接口并直接落成 `kinsliy-cli` 命令。分工：**侦察由 Muse 在带登录态的真实浏览器会话里完成，编码交给 OpenCode（DeepSeek）在隔离目录实现**；登录态与密钥永不出本地。

### 1. 侦察脚本（Playwright 无头会话）
- 复用 `kinsliy-cli` 的 `lib/browser.js`：`launch(platform, opts)` / `withPage(platform, fn, opts)`，不要另起裸 Playwright。它内置 `proxyBridge()`（从 `https_proxy/HTTPS_PROXY` 起本地 CONNECT 桥并设 `ignoreHTTPSErrors`）——**云环境直连会失败，必须走这个代理桥**；代理凭据只在内存使用、不打印。
- 打开目标页后 dump 元素树：记录可见节点的 `tag / class / 文本 / 尺寸`（`boundingBox`），配合 `uniqueScreenshot()` 截图目视确认关键区域与页面文案，不要只凭猜测写选择器。
- 登录页先确认扫码区与登录方式（扫码 / 手机号 / OAuth 等）；二维码多为**异步加载**，必须等容器里的 `<img>` / canvas 真正渲染完成再截图，并对截图做自检（文件非空、尺寸合理、非纯白/空白），否则继续等待或报错，绝不把空白二维码交给用户。
- `withPage` 异常时会自动留一份错误截图（`0600`）；侦察脚本、截图与原始响应只放临时目录，**不要放进派给 OpenCode 的隔离工作目录**。

### 2. 接口定位
- 优先**同源接口**，在真实浏览器会话内用 `page.evaluate(() => fetch(url, ...))` 发起（自动带同源 cookie 与页面语义）；不用 Node fetch 代替。
- 只读、低频：一次取数只调必要的 1–2 个接口，串行执行、间隔 ≥250–500ms；逐项删参确认最小必要参数，字段与页面显示值逐一核对，写明时间口径。
- 遇到验证码 / 滑块 / 风控页 / 302 跳登录：**立即停下来，报错并留截图与错误分类（`NEED_LOGIN` / `RISK_BLOCKED`），交还用户人工处理，不绕过、不换参数试探**。

### 3. 派活简报（写成文件交给 OpenCode / DeepSeek）
用 `~/workspace/tools/opencode-run.sh <隔离工作目录> <prompt文件> [model]` 派活，prompt 落成文件、不走 shell 引号。简报至少包含：
- **侦察事实**：页面结构与关键区域（已核实的元素树/截图结论）、登录方式与会话模型、接口清单（URL/方法/必要参数/字段路径/脱敏样例/时间口径）、错误分类与失败信号。
- **命令规格**：命令名与参数、JSON 信封、退出码、缓存 TTL、`--force` 最小间隔、会话文件 0600、测试要求（mock 用例与断言清单）。
- **红线**：只读、不逆向签名/指纹、不绕验证码、不导出 cookie、不碰登录态与密钥、不自行发布。
- **事实边界**：它不接触登录态与密钥，**不猜选择器、接口与字段口径**，一律以简报中的已核实事实为准；事实缺失就停下来问，不自行编造。

### 4. 验收闭环
- OpenCode 在隔离副本里实现代码 + mock 测试；Muse 审 diff 并跑测试，**mock 通过不等于完成**。
- Muse 自己真实扫码登录实测，核对字段与页面显示值；把**脱敏后的真实返回**喂回 OpenCode 修正字段映射与错误码，再跑一轮回归。
- 验收通过后才合并 main → CI 测试 → 发版 → 更新并同步 skill 仓（流程见 `opencode-delegate` skill）。

### 5. 成本说明
- 侦察阶段只产出少量文本（元素树/接口摘要）+ 少量截图，token 消耗低；编码、单测、文档等大量输出走外部模型（DeepSeek），把 Muse 额度留给侦察、事实核对与验收。

## 风控与安全红线（每次都要守）

- **只读、最小请求**：一次取数只调必要的 1–2 个接口，串行执行，间隔 ≥250–500ms；不并发、不遍历日期、不批量账号。
- **失败就停**：遇到 403/429、验证码、滑块、`ret != 0`、302 跳登录页，立即停止并上报（`RISK_BLOCKED` / `NEED_LOGIN`），**不自动重试、不换参数试探**。
- **不伪装、不绕过**：不逆向签名/指纹算法，不伪造设备参数，不改 UA，不接打码。
- **凭证安全**：token 不进日志/不回显；只提取业务字段；缓存只写业务字段；会话文件 0600、目录 0700；一次性登录二维码截图在登录成功后删除。
- **人工步骤交还用户**：需要扫码/验证码/二步验证时用 `task.handOff()` 结束本轮并说清下一步，绝不猜凭据。
- **浏览器依赖**：优先复用本机已装 Chrome/Edge，不默认下载 Chromium；浏览器路径覆盖只接受本机可执行文件路径，不经 shell。

## 常见坑（踩过的）

- 页面数字是首屏 SSR，**改日期/切 tab 后发起的接口**才是查询接口——务必在统计页或切换操作后再抓包。
- `page.fetch` 比 Node fetch 可靠，但只在**对应页面的上下文**里有效；接口必须与当前页面同源（或页面内 fetch 能带上 cookie）。
- `window.wx` 这类对象字段多，直接 `JSON.stringify` 会截断/巨大；先 `Object.keys`，再按路径取值。
- 「昨日阅读」通常是**阅读人数（uv）**而不是次数（pv），按页面文案确认口径，别把 `read_uv` 记成 `read_pv`。
- 时间戳：拼参数前先确认单位是秒；`+08:00` 的 00:00–23:59:59 才对得上「昨日」。
- 同一域名下可能有多个业务令牌（不同账号类型 token 不同）；契约示例里只写「从入口 URL 或会话中取」，不要把真实 token 写进文档。

## 参考文件

- `references/recon-playbook.md` — ego-browser 抓包 / 重放 / 枚举全局变量的可复制代码片段与排查清单。
- `references/contract-template.md` — 接口契约模板 + CLI 封装约定 + 输出与错误码约定。
- `scripts/capture_xhr.py` — 打开页面并抓取 XHR/Fetch JSON 响应（存 `/tmp/recon/`）。
- `scripts/replay.py` — 在页面上下文重放某个接口并按结构摘要打印响应。
