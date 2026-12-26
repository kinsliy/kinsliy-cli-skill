# kinsliy-cli-skill

`kinsliy-cli` 的配套 AI skill（中文）。装上之后，AI 就能用命令行操作
平台账号（第一版：今日头条），直接调用
`kinsliy-cli toutiao login|status|stats|works|fans|income`，
不用开浏览器一步步点。扫码登录一次，之后全是终端命令。

## 安装（两步）

> CLI 的 npm 包即将发布；skill 本身现在就可以用下面的 `npx skills add` 安装。

```bash
npm i -g kinsliy-cli                                            # 1. CLI 本体（需要 Node >= 18）
npx playwright install chromium                                 #    首次需要下载浏览器内核
npx skills add kinsliy/kinsliy-cli-skill --skill kinsliy-cli -g # 2. 本 skill 装到你的 AI 工具
```

第 2 步会把 skill 装到你所用 AI 工具的 skills 目录
（Claude Code / Codex / Cursor 等，由 `skills` CLI 自动识别）。

## 命令表（头条）

| 命令 | 作用 |
|---|---|
| `kinsliy-cli toutiao login [--wait 秒] [--json]` | 扫码登录（默认等 300 秒） |
| `kinsliy-cli toutiao logout [--purge-profile]` | 退出登录 / 删除本机 profile |
| `kinsliy-cli toutiao status [--json]` | 登录状态与账号名 |
| `kinsliy-cli toutiao stats [--json] [--force]` | 展现/阅读/粉丝/收益等数据 |
| `kinsliy-cli toutiao works [--json] [--limit 条数]` | 近期作品及单篇数据 |
| `kinsliy-cli toutiao fans [--json]` | 粉丝数 |
| `kinsliy-cli toutiao income [--json]` | 收益（元） |
| `kinsliy-cli doctor` / `platforms`（别名 `list`） | 环境检查 / 平台列表 |
| `kinsliy-cli config` | 数据目录等路径 |
| `kinsliy-cli completion <bash\|zsh\|fish>` | shell 补全脚本 |
| `kinsliy-cli --help` / `--version` | 帮助（每一级都有）/ 版本 |

所有命令支持 `--json`，统一信封 `{"ok":true,"command":"toutiao.stats","data":{...}}`，
失败为 `{"ok":false,"error":{"code":"NEED_LOGIN","message":"...","qrScreenshot":"..."}}`，
stdout 只有一份 JSON。退出码：`0` 成功、`4` 需要登录、`2` 参数错误、`1` 其他失败。
AI 调用一律加 `--json`，先看 `ok` 和 `error.code`，再读 `data`。

## 登录流程

1. `kinsliy-cli toutiao status --json`：退出码 0 = 已登录，直接取数。
2. 退出码 4 = 未登录：运行 `kinsliy-cli toutiao login --json`，
   把输出的二维码截图（`qrScreenshot`）发给账号本人，用今日头条 App 扫码。
3. 等待扫码期间不要刷新二维码、不要重复运行 login；命令会自动确认登录。
4. 登录后跑 `status` 确认账号、`stats --force` 确认数据，再汇报。

## 安全说明

- 只操作你自己的账号，遵守平台规则。
- 登录态存在本机 `~/.kinsliy-cli/profiles/toutiao`，工具从不读取、
  列出或导出其中的 cookie/密码/会话文件，profile 只传给浏览器进程。
- 不做签名逆向、不绕过平台安全验证；登录/验证码失败时停下来人工处理，
  不要循环重试。

## 内容

- `skills/kinsliy-cli/SKILL.md`：中文 skill 正文（安装检查、命令表、
  登录流程、`--json` 与退出码约定、安全红线）。
