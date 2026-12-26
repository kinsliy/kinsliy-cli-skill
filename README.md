# kinsliy-cli-skill

`kinsliy-cli` 的配套 AI skill（中文）。装上后，AI 就能用命令行操作平台账号
（第一版：今日头条），直接调用 `kinsliy-cli toutiao login|status|stats|works|fans|income`，
扫码登录一次，之后全是终端命令。

## 风控与安全（第一优先级）

- **只操作用户本人账号、只读**；不逆向签名、不拼 cookie 请求头、不绕过验证码/滑块/设备校验，
  不把工具当高频爬虫使用。
- 命中 403/429、验证码、安全验证、操作频繁等信号时立即返回 `RISK_BLOCKED`（退出码 1），
  **停止自动请求、不重试、不换模式绕行**，由人在浏览器手动处理验证。
- 默认走真实已登录浏览器会话内同源 fetch（复用常驻浏览器进程，串行请求、间隔 ≥250ms）；
  `--pure-api` 可切纯 HTTP 直连（更快但非浏览器指纹，更容易触发风控）。
- 登录态 `~/.kinsliy-cli/profiles/toutiao/session.json`（0600，含有效会话 cookie）和二维码截图
  均只在本机使用，不打印、不上传；怀疑泄露时执行 `toutiao logout --purge-profile` 并改密码。

## 安装（两步）

```bash
npm i -g kinsliy-cli                                            # 1. CLI 本体（需要 Node >= 18）
npx skills add kinsliy/kinsliy-cli-skill --skill kinsliy-cli -g # 2. 本 skill 装到你的 AI 工具
```

- 浏览器优先用本机已装的 Google Chrome / Microsoft Edge，通常**无需**下载 Chromium；
  都没有时才需要 `npx playwright install chromium`。
- 第 2 步会把 skill 装到你所用 AI 工具的 skills 目录（Claude Code / Codex / Cursor 等，
  由 `skills` CLI 自动识别）。
- 不想全局安装也可以用 `npx kinsliy-cli ...`，命令完全一样。

## 命令表（头条）

| 命令 | 作用 |
|---|---|
| `kinsliy-cli toutiao login [--wait 秒] [--json]` | 扫码登录（默认等 300 秒，`--wait 0` 只出码不等待） |
| `kinsliy-cli toutiao logout [--purge-profile]` | 退出登录（同时结束常驻浏览器）；`--purge-profile` 删除本机登录目录 |
| `kinsliy-cli toutiao status [--json]` | 登录状态与账号名 |
| `kinsliy-cli toutiao stats [--json] [--force]` | 展现/阅读/粉丝/收益等数据 |
| `kinsliy-cli toutiao works [--json] [--limit 条数]` | 近期作品及单篇数据 |
| `kinsliy-cli toutiao fans [--json]` | 粉丝数 |
| `kinsliy-cli toutiao income [--json]` | 收益（元） |
| `kinsliy-cli doctor` / `platforms`（别名 `list`） | 环境检查 / 平台列表 |
| `kinsliy-cli config` | 数据目录、session 文件、截图目录等路径 |
| `kinsliy-cli completion <bash\|zsh\|fish>` | shell 补全脚本 |
| `kinsliy-cli --help` / `--version` | 帮助（每一级都有）/ 版本 |

通用参数：`--json`（数据命令）、`--verbose`、`--no-color`、`--pure-api`（头条切纯接口模式，
默认复用真实浏览器会话）。

所有命令支持 `--json`，统一信封 `{"ok":true,"command":"toutiao.stats","data":{...}}`，
失败为 `{"ok":false,"error":{"code":"NEED_LOGIN","message":"...","qrScreenshot":"..."}}`，
stdout 只有一份 JSON。退出码：`0` 成功、`4` 需要登录、`2` 参数错误、`1` 其他失败（含 `RISK_BLOCKED`）。
AI 调用一律加 `--json`，先看 `ok` 和 `error.code`，再读 `data`；取不到的字段为 `null`（未知 ≠ 0）。

## 登录流程

1. `kinsliy-cli toutiao status --json`：退出码 0 = 已登录，直接取数，不要重复登录。
2. 退出码 4 = 未登录：运行 `kinsliy-cli toutiao login --json`，
   把 stderr 中 `qr` 事件的 `qrScreenshot` 截图发给账号本人，用今日头条 App 扫码。
3. 等待扫码期间不要刷新二维码、不要重复运行 login；命令会自动确认登录并写入 `session.json`。
   `qr` 事件只发一次（等待期间不自动换图/不重复截图）；只有用户明确说过期时才重新运行 `login`。
4. 登录后跑 `status` 确认账号、`stats --force` 确认数据，再汇报。
5. 出现 `RISK_BLOCKED` 或超时（退出码 4）就如实告诉用户，停下来等人工处理，不要循环重试。

## 内容

- `skills/kinsliy-cli/SKILL.md`：中文 skill 正文（风控与安全最高优先级、安装检查、命令表、
  登录流程、`--json` 与退出码约定、安全红线、常见问题）。
