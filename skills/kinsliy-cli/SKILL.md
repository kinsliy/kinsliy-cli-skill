---
name: kinsliy-cli
description: 用 kinsliy-cli 命令行操作平台账号（第一版：今日头条）。当用户要登录头条号、查看头条账号状态/数据/作品/粉丝/收益，或任何需要头条后台数据的任务时使用。扫码登录一次，之后全是终端命令，不用开浏览器一步步点。
---

# kinsliy-cli 使用说明（给 AI 看的）

`kinsliy-cli` 把平台账号操作封装成命令行：每个平台是一级命令，
`kinsliy-cli <平台> <子命令>`。第一版支持今日头条（`toutiao`）。

## 风控与安全（最高优先级，AI 必须先读）

- **账号安全 > 功能**：只操作用户本人账号、只读；不逆向签名、不拼 cookie、
  不绕过验证码/滑块/设备校验，不把工具当高频爬虫用。
- **遇到 `RISK_BLOCKED`（或 403/429、验证码、安全验证、操作频繁）立即停下**，
  如实告诉用户并让其在浏览器手动处理；**绝不重试、不循环、不换接口绕行**。
- **调用纪律**：`status` 一次、`stats --force` 一次即可；不要并发批量调用数据命令；
  二维码截图只发给账号本人扫码，不要转发或复用旧图；等待扫码期间 CLI 不会自动刷新二维码，
  也不会重复发 `qr` 事件/重复截图（始终同一张）；只有用户明确说二维码过期时，才重新运行 `login` 获取新码。
- **敏感文件**：`~/.kinsliy-cli/profiles/toutiao/session.json` 含有效会话 cookie（0600），
  **永不读取、列出、复制、打印或把内容发给用户**；它只用于 `storageState` 恢复登录。
  浏览器常驻进程信息 `~/.kinsliy-cli/browser-daemon.json` 同样 0600，空闲 5 分钟自动退出，
  `toutiao logout` 会一并结束它。怀疑泄露时执行 `toutiao logout --purge-profile` 并让用户在平台改密码。
- **已知风险**：默认走真实已登录浏览器会话内同源 fetch；`--pure-api` 可切纯 API 模式（更快但非浏览器指纹），
  平台风控仍可能触发验证；一旦触发就停，不要加重请求，也不要靠换模式绕过验证。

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

## 命令表（头条）

| 命令 | 作用 |
|---|---|
| `kinsliy-cli toutiao login [--wait 秒] [--json]` | 扫码登录（默认等 300 秒，`--wait 0` 只截图不等待） |
| `kinsliy-cli toutiao logout [--purge-profile]` | 退出登录；加 `--purge-profile` 删除本机登录 profile |
| `kinsliy-cli toutiao status [--json]` | 登录状态与账号名 |
| `kinsliy-cli toutiao stats [--json] [--force]` | 账号数据：展现/阅读/粉丝/收益等 |
| `kinsliy-cli toutiao works [--json] [--limit 条数]` | 近期作品及单篇数据 |
| `kinsliy-cli toutiao fans [--json]` | 粉丝数 |
| `kinsliy-cli toutiao income [--json]` | 收益（元） |
| `kinsliy-cli platforms [--json]` | 列出支持的平台（别名 `list`） |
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

所有命令都支持 `--json`（help/version/doctor/platforms/config、toutiao 全部子命令；
completion 输出脚本本身，`completion bash --json` 返回信封里带 script）。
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

## 安全红线（与开头「风控与安全」一致）

- 登录态文件 `~/.kinsliy-cli/profiles/toutiao/session.json`（可用 `KINSLIY_CLI_HOME` 覆盖）
  含有效会话 cookie（0600），**永不读取、列出、复制、打印或把内容发给用户**；
  只用于 `storageState` 恢复登录态（浏览器会话或 `--pure-api` 上下文）。
- 只操作用户自己的账号；登录、验证码、安全验证失败时停下来问用户，不重试轰炸、不绕过验证。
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
