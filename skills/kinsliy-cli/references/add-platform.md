# 模块：网站接口新增 CLI 平台

给 `kinsliy-cli` 新增一个平台（如 `kinsliy-cli xhs ...`）或给现有平台补指标时，按本模块执行。
干活的顺序固定为：**先用 `web-api-recon` 摸清接口、写契约并和用户对齐 → 再按 `kinsliy-cli` 开发规范实现 → 自检交付**。

> 不要跳过勘察直接写 `lib/<平台>.js`；也不要只凭页面 DOM 或首屏数字猜接口。

## 1. 安装依赖（一次性）

| 依赖 | 用途 | 安装 / 确认 |
|---|---|---|
| `kinsliy-cli` 仓库 | 要改的 CLI 本体 | `git clone` 到本地后 `npm install`；`node bin/kinsliy-cli.js doctor` 正常、`node bin/kinsliy-cli.js platforms` 能列出既有平台 |
| `web-api-recon` skill | 在已登录后台抓包、定位 JSON 接口、核实字段口径、产出契约 | `npx skills add kinsliy/kinsliy-cli-skill --skill web-api-recon -g`（WorkBuddy 里已装在 `~/.workbuddy/skills/web-api-recon`） |
| `ego-browser`（ego lite） | `web-api-recon` 依赖的浏览器 | `ego-browser skill` 能打印用法即已就绪 |
| 浏览器 | 扫码登录时用 | 本机 Chrome 或 Edge；无则 `npx playwright install chromium` |

说明：`web-api-recon` 与 `kinsliy-cli` skill 同仓库发布，两条安装命令互不影响，可分别装。
WorkBuddy 中 AI 会按描述自动加载这两个 skill；其他工具装完后需重开一次会话。

## 2. 怎么触发 / 怎么用

对 AI 说一句即可（话术示例）：

- 「按 `web-api-recon` 摸一下小红书后台的接口，再按 `kinsliy-cli` 规范新增 `xhs` 命令，先只出契约和方案。」
- 「给 `gzh` 再加一个『昨日分享数』字段，接口用 `web-api-recon` 核实。」
- 「照 `add-platform.md` 模块把 `xx` 平台的 `stats`/`fans` 做出来。」

AI 执行顺序：

1. 加载 `web-api-recon` skill，按其 8 步工作流完成勘察与契约；
2. 把契约写进 `docs/api-contract-<平台>.md`，**停下来与用户对齐**（命令名、子命令、指标口径、不做什么）；
3. 用户确认后，按本文第 4~6 节实现、注册、自检。

## 3. 阶段 A：勘察与契约（全部来自 `web-api-recon`）

照 `web-api-recon/SKILL.md` 执行，本仓库只需要额外保证这几点：

| 步骤 | 要点 |
|---|---|
| A1 打开会话 | `createTaskSpace("kincli-<平台>-recon")`；复用用户已登录的 ego lite profile；先 `ego-browser skill` |
| A2 抓包 | 首页数字常是 SSR，**去数据中心/统计/列表页抓带日期参数的 XHR**；记录 URL、method、postData |
| A3 验必要参数 | 用 `page.fetch` 在页面上下文重放，删掉 `fingerprint` 等可选参数；确认 `ret=0` 且字段非空 |
| A4 对口径 | 字段值必须与后台页面显示值一致；确认时区（北京时间）、时间戳单位、uv/pv 口径 |
| A5 多身份 | 同登录态多账号类型（如公众号 vs 小程序）先找账号列表接口，确认类型与入口 token |
| A6 写契约 | 按 `web-api-recon/references/contract-template.md` 写到 `docs/api-contract-<平台>.md`，敏感字段只记名字不给值 |

契约必须包含：接口清单表（用途/URL/方法/必要参数/字段路径/实测样例/口径/失败信号）、账号名来源、
时间窗口算法、敏感字段清单、拿不到的指标（明确写「拿不到」，不许用 DOM 兜底）。

**不要写的代码**：写入类接口、签名/指纹逻辑、多账号批量、带着可选指纹参数的请求。

## 4. 阶段 B：实现平台模块

### 4.1 目录与文件

```
lib/<平台>.js            # 平台模块（新增）
lib/browser.js           # 共享：本机浏览器探测/启动、session 读写、截图、脱敏（复用，不改语义）
lib/weixin-common.js     # 参考：同源多平台的共享层写法（登录流/取数/缓存/风控）
lib/cli.js               # 注册与帮助（修改）
docs/api-contract-<平台>.md  # A6 产物
```

同站点多账号类型（公众号/小程序那种）必须抽共享层，禁止复制粘贴 launch/session 代码。
平台模块导出与 `lib/gzh.js` 一致：

```js
module.exports = {
  EXIT_OK, EXIT_FAIL, EXIT_USAGE, EXIT_NEED_LOGIN,
  profileDir, sessionFile, cacheFile, hasSession,
  login,      // { wait, emit }
  logout,     // { purgeProfile }
  status,     // { code, loggedIn, account, ... }
  fetchLatest,// { ttl, force } → { code, cached, throttled, dataDate, metrics, account, fetchedAt }
};
```

### 4.2 取数硬约束

- 只用后台同源只读 JSON 接口，**禁止解析 DOM / 页面文案**；
- 会话：`profiles/<平台>/session.json`（0600，目录 0700）；需要令牌的存 `auth.json`（0600），
  只用于内存拼参，**绝不进日志/输出/缓存**；
- 串行请求，间隔 ≥250ms；单请求 10 秒超时；默认缓存 TTL 600 秒（`cache/<平台>-latest.json`）；
- `--force` 最小刷新间隔 60 秒，触发时返回缓存并标记 `throttled: true`；
- 403/429、验证码、安全验证、操作频繁、`ret != 0` → `RISK_BLOCKED`（退出码 1）**立即停止，不重试**；
- 登录态失效 → 清本地会话，返回 `NEED_LOGIN`（退出码 4），不自动反复登录；
- 未登录快捷返回：先查 `session.json` 是否存在，不存在就不启动浏览器直接返回 4；
- 错误信息统一经脱敏处理：不得出现 cookie / token / ticket / sid / 带 token 的 URL。

### 4.3 登录适配（扫码骨架复用，只换适配点）

登录页 URL、二维码选择器与就绪判断（可见 + `src` 非空 + `naturalWidth > 0`）、
登录成功判定（以服务端接口为准，轮询 ≥3 秒）、cookie 过滤（仅目标域未过期）、
账号名/类型校验、退出入口。`qr` 事件只发一次；等待期间不自动刷新二维码、不重复截图；
登录成功即删本次二维码截图。

## 5. 阶段 B：在 `lib/cli.js` 全量注册（漏一处算没加完）

1. `PLATFORMS`（`platforms --json` 与 `platforms` 文本输出）
2. `TOP_COMMANDS` 增加平台 id
3. 平台 `HELP` 常量、`SUB_HELP`（每级 `--help` 都能用）
4. `help --json` 与 `help <平台>` 分支
5. 命令分发 `switch`：`login/logout/status/stats/<指标>`
6. bash / zsh / fish 的 `completion` 补全列表
7. `doctor` / `config` 里该平台的 session 路径（**只给路径与是否存在，绝不读内容**）
8. 未知命令的 `suggest()` 候选列表

## 6. 阶段 C：自检与交付

| 检查 | 命令 / 判定 |
|---|---|
| 语法 | `for f in lib/*.js bin/*.js; do node --check "$f"; done` |
| 环境 | `node bin/kinsliy-cli.js doctor`、`platforms`、`<平台> --help`、`<平台> login --help` |
| 真机实测 | `status --json` → `login --json`（确认 `qr` 只发一次、截图非空）→ `status --json` → `stats --json --force` → 各单指标子命令；与后台页面数字逐一核对 |
| 异常路径 | 无会话 → 退出码 4 `NEED_LOGIN`；未知子命令 → 2；风控模拟/接口 `ret!=0` → 1 `RISK_BLOCKED`；单字段缺失 → 1 `FIELD_NOT_AVAILABLE` |
| JSON 契约 | `--json` 输出可整体 `JSON.parse`，stdout 只有一份 JSON，日志走 stderr；数字为 number，时间为 ISO 8601，取不到给 `null` |
| 文档 | 更新 `README.md`（安装/使用/数据与隐私/验证状态表）、`skills/kinsliy-cli/SKILL.md`（命令表、JSON 示例、登录流程、常见问题）、`package.json` 的 `version`/`description`/`keywords` |
| 打包 | `npm pack --dry-run` 文件清单正常；确认没有 session/缓存/截图入库 |
| 作品/仓库 | 两个仓库都提交：`kinsliy-cli`（代码+文档+升版本）与 `kinsliy-cli-skill`（SKILL.md + 本模块，用户重新 `npx skills add` 才能拉到新版） |

## 7. 产物清单

- [ ] `lib/<平台>.js`
- [ ] `lib/cli.js` 全量注册（第 5 节 8 项）
- [ ] `docs/api-contract-<平台>.md`
- [ ] `README.md`、`skills/kinsliy-cli/SKILL.md` 更新
- [ ] `package.json` 版本号与描述
- [ ] 实测记录（日期、样本值是否与后台一致）

## 8. 常见卡点

| 情况 | 处理 |
|---|---|
| 首页找不到接口 | 数据是 SSR；先去统计/分析页抓包，或点一次日期筛选/切 tab 再抓 |
| 接口需要 fingerprint | 先验证去掉是否仍成功；失败就如实告诉用户「该接口依赖浏览器指纹」，不要逆向签名 |
| 多账号类型 | 探清 `acct_type` 与各自入口 token；命令按类型分一级命令，会话与缓存隔离 |
| 登录方式不是扫码 | 不猜凭据、不自动填账号密码；先和用户对齐可行方案（人工登录后复用会话或暂停需求）。官方开放 API 平台可参考 `youtube`（`lib/youtube.js`、`docs/api-contract-youtube.md`）：默认 OAuth 2.0 设备码流程（无回调地址，远程 CLI + 手机授权也能用，scope 最小化，`slow_down` 退避），`--loopback` 授权码 + PKCE 仅作本机高级兜底；client 用 `setup` 向导配一次存本机、令牌只存 `profiles/<平台>/oauth.json`（0600）；提示用户 OAuth 同意屏幕 Testing 状态 refresh token 7 天过期需切 In production |
| 指标拿不到 | 在契约里写明「拿不到」，不写页面 DOM 兜底、不返回 0 冒充 |
| 发现平台风控/验证 | 立即停手，`RISK_BLOCKED`；告诉用户在浏览器人工处理，不重试不绕行 |
