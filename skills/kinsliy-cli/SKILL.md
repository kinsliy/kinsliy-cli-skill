---
name: kinsliy-cli
description: 用 kinsliy-cli 命令行操作平台账号（今日头条 / 微信公众号 / 微信小程序 / 百家号）。当用户要登录头条号/公众号/小程序/百家号、查看账号状态/数据/作品/粉丝/收益、公众号草稿/小绿书贴图（管理员扫码确认，只存草稿不自动发）、百家号健康检查与发布动态/文章，或需要给 kinsliy-cli 新增平台（含“看网站接口新增 CLI”的完整流程，配合 web-api-recon skill）、新增命令时使用。扫码登录一次，之后全是终端命令，不用开浏览器一步步点。
---

# kinsliy-cli 使用说明（给 AI 看的）

`kinsliy-cli` 把平台账号操作封装成命令行：每个平台是一级命令，
`kinsliy-cli <平台> <子命令>`。当前支持今日头条（`toutiao`）、微信公众号（`gzh`）、
微信小程序（`miniapp`）、**百家号**（`baijiahao`）。查询类命令只读、走后台自己的 JSON 接口；
百家号另提供用户明确要求的 `publish-dynamic`（发动态）与 `publish-article`（发文章），发布前自动健康检查、
只提交一次不自动重试、发布后核实作品。
公众号提供 `draft`（只存图文草稿）与 `publish-pic`（小绿书贴图：先存草稿，再走到管理员扫码确认并截图交用户扫码；
平台未要求扫码时拦截发表请求，**绝不自动发表**）。

## 风控与安全（最高优先级，AI 必须先读）

- **账号安全 > 功能**：只操作用户本人账号；查询类命令只读，写操作仅限百家号发布命令（须先通过健康检查）与公众号 `draft` / `publish-pic`；不逆向签名、不拼 cookie、
  不绕过验证码/滑块/设备校验，不把工具当高频爬虫用。
- **公众号红线**：公众号非真人自动化是封号红线——**发布只存草稿不自动发，扫码确认交用户**。
  `gzh draft` 只保存草稿，由用户在公众号 App/后台草稿箱手动发表；
  `gzh publish-pic` 先存草稿，再点「发表」到管理员扫码确认：出现扫码弹窗时把截图发给用户，**必须由账号管理员本人用微信扫码确认**，
  绝不代替用户扫码、不绕过扫码/安全验证、不重复提交；平台未弹出扫码确认时 CLI 会拦截发表请求并返回 `SCAN_NOT_TRIGGERED`（内容在草稿里），
  此时如实告诉用户去后台手动发表；等扫码超时返回 `SCAN_TIMEOUT`（未发表，草稿已保存），不要反复重试发布。
  测试/调试产生的草稿要及时清理（或告知用户），不要留在用户草稿箱。
- **遇到 `RISK_BLOCKED`（或 403/429、验证码、安全验证、操作频繁）立即停下**，
  如实告诉用户并让其在浏览器手动处理；**绝不重试、不循环、不换接口绕行**。
- **调用纪律**：`status` 一次、`stats --force` 一次即可；不要并发批量调用数据命令；
  二维码截图只发给账号本人扫码，不要转发或复用旧图；等待扫码期间 CLI 不会自动刷新二维码，
  也不会重复发 `qr` 事件/重复截图（始终同一张）；只有用户明确说二维码过期时，才重新运行 `login` 获取新码。
- **敏感文件**：`~/.kinsliy-cli/profiles/<平台>/session.json`（如 `toutiao`、`gzh`、`miniapp`、`baijiahao`）
  含有效会话 cookie（0600），**永不读取、列出、复制、打印或把内容发给用户**；
  它只用于 `storageState` 恢复登录。公众号/小程序/百家号 `profiles/<平台>/auth.json` 保存登录令牌（0600，
  同样永不读取、打印、复制或外传）。浏览器常驻进程信息 `~/.kinsliy-cli/browser-daemon.json`
  同样 0600，空闲 5 分钟自动退出，`toutiao logout` 会一并结束它；账号缓存
  `~/.kinsliy-cli/cache/<平台>-latest.json` 只存业务指标，不含 token。
  怀疑泄露时执行对应平台的 `logout --purge-profile` 并让用户在平台改密码。
- **错误脱敏（安全红线）**：任何错误信息、日志、给用户的回复都**不得包含 cookie / token / ticket / sid /
  带 token 的 URL**；CLI 已内置脱敏，AI 也不要尝试读取或复述 `session.json` / `auth.json` 内容。
- **取数模式**：头条默认走真实已登录浏览器会话内同源 fetch，`--pure-api` 可切纯 API；
  公众号 / 小程序 / 百家号同样走真实浏览器上下文内同源 fetch（真实浏览器网络栈，自动继承系统代理/证书与登录 cookie）：
  用 `auth.json` 里的 token 在**本地同源空白页**内请求后台数据接口，**不请求后台首页、不用 apiRequestContext 直连**；
  旧登录态没有 token 时，用浏览器访问一次登录入口，首个响应提交即从地址栏 URL 取 token（保存后复用），
  随后立刻切到本地空白页，不加载首页 DOM/静态资源。百家号新登录会话先经 passport `stoken` JSONP 握手
  换取百家号会话 cookie，再从 `/builder/rc/home` 页面脚本取 `token`（保存 `auth.json` 后复用）。
  页面内 fetch 单次 10 秒超时，仅网络/超时类错误重试 1 次；403/429、验证码、安全验证等风控信号立即
  `RISK_BLOCKED`，绝不重试。两种方式都遵守风控停止规则；一旦触发就停，不要加重请求，也不要靠换模式绕过验证。

## 第一步：检查安装

```bash
kinsliy-cli --version     # 没装会报错
kinsliy-cli doctor        # 检查 Node / Playwright / 浏览器 / 数据目录
```

没装就先装（需要 Node >= 18）：

```bash
npm i -g kinsliy-cli
# 浏览器优先用本机 Chrome/Edge，并自动探测已有 Playwright Chromium；都没有才需 npx playwright install chromium
kinsliy-cli doctor                # 确认输出「环境检查：正常」
```

（本 skill 由 `npx skills add kinsliy/kinsliy-cli-skill --skill kinsliy-cli -g` 安装，与 CLI 分开装。）
浏览器优先用本机已装的 Chrome/Edge，无需下载 Chromium；所有取数都走后台 JSON 接口、
不解析页面 DOM。默认复用常驻浏览器会话（同源 fetch，请求指纹来自真实浏览器），
空闲 5 分钟自动退出；需要纯 HTTP 直连时加 `--pure-api`，不启动浏览器。

不想全局安装也可以用 `npx kinsliy-cli ...`，命令完全一样。

## 命令表

### 今日头条（toutiao）

| 命令 | 作用 |
|---|---|
| `kinsliy-cli toutiao login [--wait 秒] [--json]` | 扫码登录（默认等 300 秒，`--wait 0` 只截图不等待） |
| `kinsliy-cli toutiao logout [--purge-profile]` | 退出登录；加 `--purge-profile` 删除本机登录 profile |
| `kinsliy-cli toutiao status [--json]` | 登录状态与账号名 |
| `kinsliy-cli toutiao stats [--json] [--force]` | 账号数据：展现/阅读/粉丝/收益等 |
| `kinsliy-cli toutiao works [--json] [--limit 条数]` | 近期作品及单篇数据 |
| `kinsliy-cli toutiao fans [--json]` | 粉丝数 |
| `kinsliy-cli toutiao income [--json]` | 收益（元） |

### 微信公众号（gzh，真实浏览器会话内同源接口取数）

| 命令 | 作用 |
|---|---|
| `kinsliy-cli gzh login [--wait 秒] [--json]` | 扫码登录公众号（扫码时手机上要选**公众号**账号，不是小程序） |
| `kinsliy-cli gzh logout [--purge-profile]` | 退出登录 / 删除本机凭据 |
| `kinsliy-cli gzh status [--json]` | 登录状态与公众号名 |
| `kinsliy-cli gzh stats [--json] [--force] [--ttl 秒]` | 昨日数据：粉丝数/新增关注/取关/阅读人数/分享人数等 |
| `kinsliy-cli gzh fans [--json] [--force]` | 粉丝数（累计关注人数） |
| `kinsliy-cli gzh reads [--json] [--force]` | 昨日阅读人数（UV） |
| `kinsliy-cli gzh works [--json] [--limit 条数]` | 已发表文章列表：标题、阅读、分享、发布时间、链接（默认 10 条，最多 20；已删除内容自动过滤） |
| `kinsliy-cli gzh profile [--json]` | 公众号资料：名称/微信号(gh_)/简介/头像 URL/是否认证/粉丝数（包装对齐用） |
| `kinsliy-cli gzh health [--json]` | 违规记录、警告、原创声明状态（是否可声明原创、审核中、已声明篇数） |
| `kinsliy-cli gzh income [--json]` | 流量主状态与收益；未开通时返回未满足条件（实名认证、粉丝数） |
| `kinsliy-cli gzh draft --title <标题> (--content <正文> \| --content-file <文件>) [--image 图]... [--cover-index N] [--author 作者] [--abstract 摘要] [--json]` | 新建图文草稿：标题+正文+正文图片+封面（默认从正文第 1 张图选封面）；**只保存草稿不发表**，返回 `draftId` |
| `kinsliy-cli gzh publish-pic (--image 图)... [--text 短文] [--title 标题] [--wait 秒] [--draft-only] [--json]` | 小绿书贴图：图片 1~20 张+短文（≤1000 字，标题选填）；先存草稿→点「发表」→管理员扫码确认时截图交用户扫码（`--wait` 默认 240 秒）；`--draft-only` 只存草稿；平台未要求扫码时拦截不发表（`SCAN_NOT_TRIGGERED`） |

### 微信小程序（miniapp，真实浏览器会话内同源接口取数）

| 命令 | 作用 |
|---|---|
| `kinsliy-cli miniapp login [--wait 秒] [--json]` | 扫码登录小程序（扫码时手机上要选**小程序**账号，不是公众号） |
| `kinsliy-cli miniapp logout [--purge-profile]` | 退出登录 / 删除本机凭据 |
| `kinsliy-cli miniapp status [--json]` | 登录状态与小程序名 |
| `kinsliy-cli miniapp stats [--json] [--force] [--ttl 秒]` | 昨日核心数据：访问人数(UV)/累计用户数/打开次数/新增用户/交易等 |
| `kinsliy-cli miniapp uv [--json] [--force]` | 昨日访问人数（UV） |
| `kinsliy-cli miniapp users [--json] [--force]` | 累计用户数 |

### 百家号（baijiahao，真实浏览器会话内同源接口取数）

| 命令 | 作用 |
|---|---|
| `kinsliy-cli baijiahao login [--wait 秒] [--json]` | 扫码登录（手机百度 App 扫码并确认） |
| `kinsliy-cli baijiahao logout [--purge-profile]` | 退出登录 / 删除本机凭据 |
| `kinsliy-cli baijiahao status [--json]` | 登录状态与百家号昵称 |
| `kinsliy-cli baijiahao stats [--json] [--force] [--ttl 秒]` | 总览：粉丝数/阅读量/昨日收益/本月收益（当前账号无明细子端，先用首页总览） |
| `kinsliy-cli baijiahao works [--json] [--limit 条数]` | 近期作品（图文/动态）及状态、阅读、互动数据 |
| `kinsliy-cli baijiahao fans [--json] [--force]` | 粉丝数 |
| `kinsliy-cli baijiahao income [--json] [--force]` | 昨日收益 / 本月收益 |
| `kinsliy-cli baijiahao health [--json]` | 信用分/警告/权益 + 发布前健康检查（账号状态、近期作品审核异常） |
| `kinsliy-cli baijiahao publish-dynamic --content <文案> --image <图> [--topic 话题]... [--ai-declare] [--dry-run] [--json]` | 发动态：文案 + 1~9 图 + 话题（未传时自动从 `#话题#` 解析）+ AI 创作声明；发布前健康检查、只提交一次、发布后核实 |
| `kinsliy-cli baijiahao publish-article --title <标题≤20字> --content <正文> --image <图>... [--cover 图] [--abstract 摘要] [--topic 话题]... [--category ID] [--ai-declare] [--draft] [--dry-run] [--json]` | 发文章：标题 ≤20 字 + 正文（纯文本/HTML/`--content-file`）+ 2~3 图 + 封面（默认首图）；`--draft` 只存草稿；发布前健康检查、只提交一次、发布后核实 |

### 通用命令

| 命令 | 作用 |
|---|---|
| `kinsliy-cli platforms [--json]` | 列出支持的平台及各自子命令（别名 `list`） |
| `kinsliy-cli doctor [--json]` | 环境检查（不触发登录） |
| `kinsliy-cli config [--json]` | 数据目录/profile/截图目录等路径 |
| `kinsliy-cli completion <bash\|zsh\|fish>` | 输出 shell 补全脚本 |
| `kinsliy-cli --version` / `-v` | 版本 |

**不确定用法先跑 `--help`**：每一级都有中文帮助
（`kinsliy-cli --help`、`kinsliy-cli toutiao --help`、`kinsliy-cli toutiao login --help`，
`-h` / `-help` / `help` 均可），`kinsliy-cli help --json` 输出机器可读命令清单。
通用参数：`--json`（数据命令）、`--verbose`（日志走 stderr）、`--no-color`、`--pure-api`（头条切纯 API 模式，默认真实浏览器会话）
（输出本来无颜色，也尊重 `NO_COLOR`）。

## JSON 输出契约（AI 调用一律加 --json）

所有命令都支持 `--json`（help/version/doctor/platforms/config 以及 toutiao / gzh / miniapp / baijiahao
全部子命令；completion 输出脚本本身，`completion bash --json` 返回信封里带 script）。
统一信封结构，字段名英文且稳定：

- 成功：`{"ok":true,"command":"toutiao.stats","data":{...}}`，退出码 0
- 失败：`{"ok":false,"command":"toutiao.status","error":{"code":"NEED_LOGIN","message":"中文说明","qrScreenshot":"<路径>"}}`
- `--json` 时 stdout 只有这一份 JSON，可整体 `JSON.parse`；进度/日志走 stderr
  （login 的 qr 事件在 stderr，最终结果信封在 stdout）。
- 数字字段是 number 类型（fans/income/impressions/reads 等），时间是 ISO 8601；
  取不到的字段给 `null`（未知 ≠ 0，不要把 null 当 0 汇报）。
- 退出码与 JSON 一致：ok=true → 0；NEED_LOGIN → 4；参数错误（USAGE）→ 2；其他失败 → 1。
- `RISK_BLOCKED`（退出码 1）：触发平台风控/安全验证，**立即停止，不重试、不换模式绕行**，
  如实告知用户并在浏览器手动处理验证后再试。

AI 调用顺序：先看 `ok`，失败看 `error.code`（NEED_LOGIN 走登录流程；RISK_BLOCKED 立即停），成功再读 `data`。

示例（占位数字）：

```json
{"ok":true,"command":"toutiao.stats","data":{"platform":"toutiao","cached":false,"fetchedAt":"2026-01-01T00:00:00.000Z","metrics":{"fans":123,"impressions":4567,"reads":890,"earnings_cny":12.34},"worksCount":20}}
{"ok":false,"command":"toutiao.status","error":{"code":"NEED_LOGIN","message":"未登录头条号，请运行 kinsliy-cli toutiao login 扫码登录。","qrScreenshot":"/path/to/toutiao-login-20260101-120000-000.png","next":"kinsliy-cli toutiao login"},"data":{"platform":"toutiao","loggedIn":false}}
```

## 登录流程（最重要，照做）

1. 先跑 `kinsliy-cli toutiao status --json`。退出码 0 = 已登录，直接取数，不要重复登录。
2. 退出码 4 = 未登录。跑 `kinsliy-cli toutiao login --json`（默认等 300 秒）。
3. 收到 stderr 里的 `qr` 事件后，**立刻把 `qrScreenshot` 这张截图发给用户**，请用户用今日头条 App 扫码确认。
   截图文件名带时间戳、每次唯一，不要改名复用旧图（客户端会缓存旧二维码）。
   `qr` 事件只在二维码真正加载出来后发一次，等待期间不会重复发、也不会自动换图。
4. 等待期间**不要**刷新二维码、不要重复运行 login、不要循环重试。命令自己会轮询，
   用户扫完后 stdout 输出 `{"ok":true,"command":"toutiao.login",...}` 信封并以退出码 0 结束。
   只有用户明确说“二维码过期/扫不上”时，才重新运行 `login` 生成新二维码。
5. 登录成功后必须验证再汇报：跑 `toutiao status --json` 确认账号名，
   再跑 `toutiao stats --json --force` 确认能取到数据。两步都通才算登录完成。
6. 超时（退出码 4）就把情况告诉用户，问用户是否重新出码；不要自己连着重试。
7. 其它平台流程完全一致：把 `toutiao` 换成 `gzh`、`miniapp` 或 `baijiahao` 即可。
   - `gzh` 扫码时手机上必须选**公众号**账号，`miniapp` 必须选**小程序**账号；选错会返回
     `ACCOUNT_TYPE_MISMATCH`（退出码 1），不要重试，问清用户后重新 `login` 并选对账号类型。
   - `baijiahao` 用**手机百度 App**扫码并在手机弹窗点“确认登录”；扫码后新会话需经 `stoken` 握手换取百家号令牌（CLI 自动重试等待，最多约 60 秒）。
   - 公众号 / 小程序 / 百家号登录成功后会自动删除本次二维码截图；超时则保留截图供用户继续扫，但同样不要重复运行 login。

## 安全红线（与开头「风控与安全」一致）

- 登录态文件 `~/.kinsliy-cli/profiles/<平台>/session.json`（可用 `KINSLIY_CLI_HOME` 覆盖）
  含有效会话 cookie（0600），**永不读取、列出、复制、打印或把内容发给用户**；
  只用于 `storageState` 恢复登录态（浏览器会话或 `--pure-api` 上下文）。
- 只操作用户自己的账号；登录、验证码、安全验证失败时停下来问用户，不重试轰炸、不绕过验证。
- 百家号发布属于对外可见操作：发布前必须用户明确要求，先看 `health`，`--dry-run` 预检，发布只提交一次、不自动重试；测试发布后及时用模块清理接口删除测试内容。
- 公众号：`draft` 只存草稿、不发表；`publish-pic` 到了管理员扫码确认就把截图发用户、由用户本人扫码，扫码事件在 `--json` 模式下是 stderr 的 `scan_required` 事件（带 `screenshot` 路径）；出现 `NEED_LOGIN`（退出码 4，编辑器登录态失效）按登录流程处理；测试草稿用完清理。
- 汇报数据以命令 JSON 输出为准；取不到就如实说取不到，不编数字，不把 `null` 当 `0`。
- 二维码截图只发给账号本人扫码，不转发、不复用旧图；缓存数据不发送到无关位置。

## 常见问题

- `doctor` 说未找到浏览器：安装 Google Chrome 或 Microsoft Edge 即可（doctor 会自动探测已有 Playwright Chromium 缓存），
  仍找不到再运行 `npx playwright install chromium`。
- 浏览器常驻进程：默认复用已启动的 Chrome，空闲 5 分钟自动退出；`toutiao logout` 会结束它。
  想完全不启浏览器可取数时加 `--pure-api`（更快，但更容易触发平台风控，不要用它绕过验证）。
- `status` 退出码 4 但之前登录过：登录态过期了，重新走上面的登录流程扫一次即可。
- `stats` 退出码 1 且提示未提取到数据：先 `status` 确认登录，再 `--force` 重试一次；
  还不行就如实汇报，可能是平台页面改版，不要循环重试。

## 模块：网站接口新增 CLI 平台（配合 web-api-recon skill）

要新增平台（如 `kinsliy-cli xx ...`）或给现有平台补指标时走这个模块：**先用 `web-api-recon` 摸清接口、写契约并和用户对齐，再写代码**。
完整手册见 `references/add-platform.md`（依赖安装、阶段 A/B/C 分步流程、注册位置、自检表、产物清单、常见卡点）。

### 依赖与安装（一次性）

```bash
# 勘察 skill（抓包找接口、核对字段口径）；与 kinsliy-cli skill 同仓库，可单独装
npx skills add kinsliy/kinsliy-cli-skill --skill web-api-recon -g
ego-browser skill        # 确认 ego-browser(ego lite) 可用，先读它输出的用法
# 本仓库（改代码的环境）
cd kinsliy-cli && npm install && node bin/kinsliy-cli.js doctor && node bin/kinsliy-cli.js platforms
```

WorkBuddy 中 `web-api-recon` 已在 `~/.workbuddy/skills/web-api-recon`，AI 会按描述自动加载；其他工具装完 skill 后重开一次会话。

### 怎么用

对 AI 说：「按 `web-api-recon` 摸一下 XX 后台的接口，再按 `kinsliy-cli` 规范新增 `xx` 平台，先只出契约和方案」。
AI 执行顺序：

1. **阶段 A 勘察**（`web-api-recon`，不动业务代码）：ego-browser 抓 XHR → 删可选参数重放验证 → 与后台页面核对口径/时区/多账号类型 → 按 `web-api-recon/references/contract-template.md` 写 `docs/api-contract-<平台>.md` → 与用户拍板（命令名、子命令、指标、不做什么）。
2. **阶段 B 实现**：新建 `lib/<平台>.js`（复用 `lib/browser.js`，同站点多类型学 `lib/weixin-common.js` 抽共享层）→ `lib/cli.js` 全量注册（`PLATFORMS`/`TOP_COMMANDS`/`HELP`/`SUB_HELP`/`help --json`/分发/`completion`/`doctor`/`config`/`suggest`）→ 纯接口取数、串行 ≥250ms、缓存 TTL 600s、`--force` 最小 60s、风控即停、错误脱敏。
3. **阶段 C 自检交付**：`node --check` → 真机实测 `status`→`login`→`status`→`stats --force` 各指标对上 → 异常路径退出码 4/2/1 → 更新 `README.md` 与本 SKILL 命令表 → 升 `package.json` 版本 → 两个仓库同步提交并重新发布 skill。

### 红线

- 数据只走后台同源只读 JSON 接口，**不解析 DOM/文案取数**；默认只加只读命令，写操作（如百家号发布）仅在用户明确要求时提供，并强制健康检查、只提交一次、不自动重试、发布后核实。
- 不逆向签名/指纹、不伪造 cookie/UA、不绕过验证码；实测去掉的 `fingerprint` 等可选参数不要带。
- 403/429、验证码、安全验证、操作频繁、`ret != 0` → `RISK_BLOCKED` 立即停止，不重试不换接口。
- 接口拿不到的指标就在契约里写「拿不到」，不用 DOM 兜底、不返回 0 冒充。

## 新增平台 / 新增命令的开发规范（改 kinsliy-cli 时必读）

给 CLI 加新网站（一级命令）或新子命令时，必须遵守以下约定，保证 AI 调用方式和风控行为不变。

### 1. 命令命名与注册

- 平台 id 用小写短名（如 `toutiao`、`gzh`、`miniapp`、`baijiahao`），命令固定为
  `kinsliy-cli <平台> <子命令>`；默认只加只读命令，写操作（发布等）仅在用户明确要求时提供，并强制健康检查、只提交一次、不自动重试、发布后核实。
- 统一子命令：`login`、`logout`、`status`、`stats` 必须有；平台特有指标再另加短名
  （如 `works`、`fans`、`income`、`reads`、`uv`、`users`、`health`、`publish-dynamic`、`publish-article`）。`stats` 返回该平台核心指标全集。
- 在 `lib/cli.js` 同步注册：`PLATFORMS`（`platforms --json`）、`TOP_COMMANDS`、平台 `HELP` 与
  每级 `--help` 文案、命令分发、`help --json`、bash/zsh/fish `completion`、`doctor`/`config`
  的 session 路径（只给路径与是否存在，绝不读内容）。漏一处都算没加完。

### 2. 模块与接口契约

- 每个平台一个 `lib/<平台>.js`，导出：`EXIT_*`、`login({wait, emit})`、
  `logout({purgeProfile})`、`status()`、`fetchLatest({ttl, force})`、
  `sessionFile()`、`hasSession()`（供 doctor/config 使用）。
- 浏览器启动、本机浏览器探测、代理桥、目录与 `storageState` 读写统一复用 `lib/browser.js`；
  同一站点多账号可像 `lib/weixin-common.js` 那样抽共享层，禁止复制粘贴 launch/session 代码。
- `--json` 统一信封（`{ok:true,command,data}` / `{ok:false,command,error:{code,message}}`），
  stdout 只输出这一份 JSON，进度与日志走 stderr；退出码固定 0 成功 / 4 需登录 / 2 用法错误 / 1 其他失败。
- 字段名英文稳定、数字是 number、时间为 ISO 8601；取不到的字段给 `null`，未知不等于 0。
  错误码固定：`NEED_LOGIN`、`RISK_BLOCKED`、`USAGE`、`FETCH_FAILED`、`FIELD_NOT_AVAILABLE`、
  `ACCOUNT_TYPE_MISMATCH`、`LOGOUT_NOT_CONFIRMED` 等，不要自造同义码。
- 未登录快捷返回：先查 `session.json` 是否存在（不启动浏览器），不存在直接退出码 4、`qrScreenshot: null`。

### 3. 登录（按站点需要写适配，公共骨架复用）

扫码流程本身是同一套：开浏览器 → 打开登录页 → 等二维码就绪 → 截唯一一张图（0600）→
只发一次 `qr` 事件 → 每 3 秒轮询登录态 → 成功后写 `session.json`。**新网站只需换下面这些适配点**：

| 适配点 | 说明 |
|---|---|
| 登录页 URL | 该平台后台登录地址 |
| 二维码选择器 + 就绪判断 | 必须等图片真正加载（可见、`src` 非空、`naturalWidth > 0`）再截图，避免空图 |
| 登录成功判定 | 以服务端接口 / 登录态接口为准，**不看页面文案**；轮询间隔 ≥3 秒 |
| cookie 过滤 | 只保存目标域未过期 cookie 的 `storageState`，写 `profiles/<平台>/session.json`（0600） |
| 账号名 / 类型校验 | 能拿账号名就拿；多账号类型（如公众号 vs 小程序）必须校验类型匹配 |
| 退出入口 | 清本机 session；`--purge-profile` 只允许删数据目录下的 profile |

硬规则：`qr` 事件只发一次、等待期间不自动刷新二维码、不重复截图；只有用户明确说过期重跑 `login`
才生成新码；登录成功/失败都要在 stdout 给出最终信封；出现风控信号立即 `risk_blocked` 停止。
新平台若与现有站点同源，应扩展共享层而不是重写。

### 4. 取数与风控

- 全部数据走平台后台自己的同源只读 JSON 接口，**禁止解析页面 DOM/文案取数**；接口地址、
  参数、字段映射写进模块注释并注明实测日期与样本值。
- 串行请求、间隔 ≥250ms；默认缓存 TTL 600 秒；新平台 `--force` 应加最小刷新间隔节流
  （公众号 / 小程序为 60 秒，触发时返回缓存并标 `throttled: true`）。
- 缓存只写业务字段（`fetchedAt`、`dataDate`、`metrics` 等），**绝不写 token/ticket/cookie/原始响应**。
- 403/429、验证码、安全验证、操作频繁等信号一律 `RISK_BLOCKED` 立即停止，不重试、不循环、
  不换接口绕行；不逆向签名、不伪造 cookie/UA、不绕过验证。
- 请求日志和错误信息不得出现 token 或带 token 的 URL。

### 5. 新增一个子命令的最小步骤

1. 在该平台模块里新增提取/返回字段（复用现有 `fetchLatest` 缓存；`stats` 的 `metrics` 包含它）。
2. `lib/cli.js` 的子命令列表、分发 `switch`、帮助文案、`completion` 列表里同步加上。
3. 单字段命令（如 `fans`/`reads`）字段缺失时返回 `FIELD_NOT_AVAILABLE`（退出码 1），不要返回 0。
4. 更新 `README.md` 与本 `SKILL.md` 的命令表、JSON 示例、登录/常见问题说明。

### 6. 提交前自检

- 用真实账号实测：`status` → `login`（确认 `qr` 只发一次、截图非空可见）→ `status` → `stats --force`
  → 各字段与后台页面一致；再验证 `session.json` 失效后 `status` 退出码 4、不报错崩溃。
- `--json` 输出可整体 `JSON.parse`；无会话/未知子命令/风控模拟的退出码分别为 4/2/1。
- 确认没有把 `session.json`、缓存、截图提交进 git；`npm pack --dry-run` 文件清单正常；
  改动 CLI 后同步更新本 skill 并升版本发布。
