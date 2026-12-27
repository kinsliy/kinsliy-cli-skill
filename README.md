# kinsliy-cli-skill

`kinsliy-cli` 的配套 AI skill（中文）。装上后，AI 就能用命令行操作平台账号
（今日头条 `toutiao` / 微信公众号 `gzh` / 微信小程序 `miniapp` / 百家号 `baijiahao` / YouTube `youtube`），扫码或浏览器登录一次，
之后全是终端命令；也包含「网站接口新增 CLI 平台」模块与开发规范
（配合 `web-api-recon` skill：抓包找接口 → 写契约 → 实现平台 → 自检交付）。

## 风控与安全（第一优先级）

- **只操作用户本人账号**：查询类命令只读，写操作仅限头条 `publish-micro` / `publish-article`（发布前健康+防重复检查、只提交一次、作品列表/作品管理核实）与 `profile-update`（默认预览，`--confirm` 才保存）、百家号 `publish-dynamic` / `publish-article` / `delete`（单条，必须 `--type` + `--confirm`）、公众号 `draft`（只存草稿）/ `publish-pic`（先存草稿，到管理员扫码确认时截图交用户本人扫码；平台未要求扫码时拦截发表请求，**绝不自动发表**）与 YouTube `upload`（仅 `--oauth`，默认 unlisted，`--public` 才公开）、`profile`（仅 `--oauth`，需 `--confirm`）；不逆向签名、不拼 cookie 请求头、不绕过验证码/滑块/设备校验，
  不把工具当高频爬虫使用。
- **公众号红线**：公众号非真人自动化是封号红线——**发布只存草稿不自动发，扫码确认交用户**。
  `gzh draft` 只保存草稿，由用户在公众号 App/后台草稿箱手动发表；`gzh publish-pic` 到管理员扫码确认时把截图发给用户，由账号管理员本人用微信扫码确认；
  不代替用户扫码、不绕过扫码/安全验证、不重复提交。平台未要求扫码时拦截（`SCAN_NOT_TRIGGERED`）；扫码超时未发表（`SCAN_TIMEOUT`，草稿已保存），不要反复重试。
- 命中 403/429、验证码、安全验证、操作频繁等信号时立即返回 `RISK_BLOCKED`（退出码 1），
  **停止自动请求、不重试、不换模式绕行**，由人在浏览器手动处理验证。
- 默认走真实已登录浏览器会话内同源 fetch（复用常驻浏览器进程，串行请求、间隔 ≥250ms）；
  `--pure-api` 可切纯 HTTP 直连（更快但非浏览器指纹，更容易触发风控）。
- 登录态 `~/.kinsliy-cli/profiles/<平台>/session.json`（`toutiao` / `gzh` / `miniapp` / `baijiahao`，0600，
  含有效会话 cookie）及公众号/小程序/百家号 `auth.json`（登录令牌，0600）均只在本机使用，不打印、不上传；
  错误信息与日志统一脱敏，永不输出 cookie/token/ticket/sid 或带 token 的 URL。
  YouTube 默认打开本机 Chrome 用 Google 账号普通登录（只读、无需 OAuth 客户端），会话存 `~/.kinsliy-cli/profiles/youtube/session.json`（0600），
  `status/stats/works/profile` 从 Studio 同源只读接口取数。上传、改资料和旧 OAuth 用 `--oauth`：令牌存 `profiles/youtube/oauth.json`（0600），
  OAuth 客户端由用户自备、不随包分发；`client.json`/`uploads.json`/`upload-sessions/` 同样只在本机使用。
  怀疑泄露时执行对应平台 `logout --purge-profile` 并改密码（YouTube 同时到 Google 账号撤销授权）。

## 安装（两步）

```bash
npm i -g kinsliy-cli                                            # 1. CLI 本体（需要 Node >= 18）
npx skills add kinsliy/kinsliy-cli-skill --skill kinsliy-cli -g # 2. 本 skill 装到你的 AI 工具
```

要给 kinsliy-cli 新增平台（网站接口 → CLI）时，再装一个勘察 skill：

```bash
npx skills add kinsliy/kinsliy-cli-skill --skill web-api-recon -g  # 用 ego-browser 抓包找接口、核对字段口径
```

- 浏览器优先用本机已装的 Google Chrome / Microsoft Edge，通常**无需**下载 Chromium；
  都没有时才需要 `npx playwright install chromium`。
- 第 2 步会把 skill 装到你所用 AI 工具的 skills 目录（Claude Code / Codex / Cursor 等，
  由 `skills` CLI 自动识别）。
- 不想全局安装也可以用 `npx kinsliy-cli ...`，命令完全一样。

## 命令表

- **头条 `toutiao`**：`login` / `logout` / `status` / `stats` / `works [--since]` / `fans` / `income` / `profile` / `profile-update`（默认预览，`--confirm` 才提交） / `health` / `comments` / `publish-micro`（支持 `--force-clear`、草稿空文案准确判定、图片步骤等待与失败重试一次） / `publish-article`（发布前健康+重复检查、只提交一次、作品列表核实；`--pack` 支持 meta 图片相对路径/回退扫描）
  （默认复用真实浏览器会话，`--pure-api` 切纯接口）。
- **公众号 `gzh`**（真实浏览器会话内同源接口取数 + 真实后台编辑器）：`login` / `logout` / `status` / `stats [--days N]` / `fans` / `reads` / `works` / `drafts`（详情重判 kind、真实图片数/字数/残留占位符）/ `draft-show` / `draft-delete`（需 `--confirm`，回读确认）/ `profile` / `health` / `income` / `draft`（占位符原位插图、`--cover` 独立封面、`--cover-index` 按正文显示顺序、`--dry-run`、标题查重、`--idempotency-key`，只存草稿）/ `publish-pic`（逐张等缩略图加载完、缺图自动清理坏草稿，存草稿 + 管理员扫码确认时截图交用户扫码，绝不自动发表）。
- **小程序 `miniapp`**（真实浏览器会话内同源接口取数）：`login` / `logout` / `status` / `stats` / `uv` / `users` / `versions` / `review` / `filing` / `income` / `release`。
- **百家号 `baijiahao`**（真实浏览器会话内同源接口取数）：`login` / `logout` / `status` / `stats` / `works` / `fans` / `income` / `health` / `publish-dynamic` / `publish-article` / `delete`（单条删除，默认预览，`--type` + `--confirm` 才执行）；超时返回 `TIMEOUT` 不当风控，新账号 `health.credit.scoreStatus:"not_generated"` 有明确说明。
- **YouTube `youtube`**（默认：浏览器普通登录只读，无需 Google Cloud）：`login` / `logout` / `status` / `stats` / `works` / `profile`
  （`works` 含 Shorts；`profile` 从 Studio + 频道 About 页面取数；`stats.shorts_views` 暂为 `null`）。
  **上传/改资料/旧 OAuth**：`login --oauth`（需自备 OAuth 客户端，`setup` 向导一次）、`upload`（默认不公开、断点续传、幂等）、`profile` 更新（需 `--confirm`）。
- **通用**：`doctor`、`platforms`（别名 `list`）、`config`、`completion <bash|zsh|fish>`、
  `--help`、`--version`。

详细子命令、JSON 示例与帮助以 `skills/kinsliy-cli/SKILL.md` 为准（每级都支持 `--help`）。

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
6. YouTube 默认不是扫码：未登录时跑 `youtube login --json`，stderr 发 `browser_opened` 并打开本机**可见 Chrome 的 YouTube Studio 登录页**；
   请用户在窗口中用 Google 账号正常登录（验证码/两步验证由用户完成，不索要密码、不代填）。成功后 CLI 自动保存 `session.json`，stdout 返回 `flow:"browser"`、`authMode:"browser"`、`readonly:true`；
   随后跑 `youtube status` / `stats` / `works` / `profile` 验证。浏览器会话只读，上传/改资料会报 `BROWSER_READONLY`。
   仅 `--oauth` 才需要先 `youtube setup` 配一次 OAuth 客户端（Google Cloud，同意屏幕 Testing 时 refresh token 7 天过期，需切 In production），再 `youtube login --oauth`（设备码或 `--loopback`）。
   上传前先 `--dry-run`，默认 `unlisted`，未经用户明确要求不加 `--public`。

## 内容

- `skills/kinsliy-cli/SKILL.md`：中文 skill 正文（风控与安全最高优先级、安装检查、各平台命令表、
  登录流程、`--json` 与退出码约定、安全红线、常见问题）。
- `skills/kinsliy-cli/references/add-platform.md`：「网站接口新增 CLI 平台」模块完整手册
  （`web-api-recon` 安装与用法、阶段 A 勘察 → 阶段 B 实现 → 阶段 C 自检交付、产物清单、常见卡点）。
- 同一文件（SKILL.md）里的「模块：网站接口新增 CLI 平台」入口 +「新增平台 / 新增命令的开发规范」：
  命名与注册、模块接口契约、按站点登录适配点、取数与风控红线、新增子命令步骤、提交前自检清单。
- `skills/web-api-recon/`：接口勘察 skill（ego-browser 抓包 / 重放 / 字段契约模板 / 抓包与重放脚本），
  可单独安装：`npx skills add kinsliy/kinsliy-cli-skill --skill web-api-recon -g`。
