---
name: kinsliy-cli
description: 用 kinsliy-cli 命令行操作平台账号（今日头条 / 微信公众号 / 微信小程序 / 百家号 / YouTube / 微信表情开放平台）。当用户要登录头条号/公众号/小程序/百家号/YouTube、查看账号状态/数据/作品/粉丝/收益、头条健康/资料/资料修改/评论/发布微头条与图文文章、公众号草稿/小绿书贴图（管理员扫码确认，只存草稿不自动发）、百家号健康检查与发布动态/文章、YouTube 浏览器普通登录只读/视频列表/视频上传（仅 --oauth，默认不公开、断点续传、不重复上传）/频道资料查询更新，或需要给 kinsliy-cli 新增平台（含“看网站接口新增 CLI”的完整流程，配合 web-api-recon skill）、新增命令时使用。扫码或浏览器登录一次，之后全是终端命令。
---

# kinsliy-cli 使用说明（给 AI 看的）

`kinsliy-cli` 把平台账号操作封装成命令行：每个平台是一级命令，
`kinsliy-cli <平台> <子命令>`。当前支持今日头条（`toutiao`）、微信公众号（`gzh`）、
微信小程序（`miniapp`）、**百家号**（`baijiahao`）、**YouTube**（`youtube`）。头条/公众号/小程序/百家号走扫码登录与后台同源 JSON 接口；
百家号另提供用户明确要求的 `publish-dynamic`（发动态）、`publish-article`（发文章）与 `delete`（单条删除），发布前自动健康检查、
只提交一次不自动重试、发布后核实作品。公众号提供 `draft`（只存图文草稿）与 `publish-pic`（小绿书贴图：先存草稿，再走到管理员扫码确认并截图交用户扫码；
平台未要求扫码时拦截发表请求，**绝不自动发表**）。**YouTube 默认是浏览器普通登录只读**：`youtube login` 打开本机 Chrome 的 YouTube Studio
登录页，用户用 Google 账号正常登录（无需 Google Cloud/OAuth 客户端），保存本机浏览器会话；
`status/stats/works/profile` 从 YouTube Studio 同源只读接口取数。旧官方 OAuth 路径保留给上传、资料更新和 `--oauth` 兼容：
先 `youtube login --oauth`（需用户自备 OAuth 客户端，`setup` 向导仅此模式需要）；上传默认不公开（`unlisted`），
只有 `--public` 才公开，支持断点续传与重复运行不重复上传；`profile` 更新需 `--confirm` 且仅 `--oauth` 模式支持。

## 风控与安全（最高优先级，AI 必须先读）

- **账号安全 > 功能**：只操作用户本人账号；查询类命令只读，写操作仅限头条 `publish-micro` / `publish-article`（发布前健康+防重复检查、只提交一次、列表核实）与 `profile-update`（默认预览，`--confirm` 才保存）、
  百家号发布命令（必须先通过健康检查）与单条 `delete --type article|dynamic --confirm`、公众号 `draft` / `publish-pic` 以及
  YouTube `upload`（上传视频，默认 `unlisted`，只有用户明确要求公开时才加 `--public`）与 `profile` 更新（必须加 `--confirm`）；
  不逆向签名、不拼 cookie、不绕过验证码/滑块/设备校验，不把工具当高频爬虫用。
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
  **YouTube** 默认的 `profiles/youtube/session.json`（浏览器登录 storageState，0600）同样永不读取/打印/外传；
  `--oauth` 模式的 `oauth.json`（Google `accessToken`/`refreshToken` 与 client 信息，0600）、
  `client.json`（用户自备 OAuth 客户端，0600）、`uploads.json`（上传记账）与 `upload-sessions/`（未完成上传会话）
  同样**永不读取、打印、复制或外传**；OAuth 客户端由用户自备，CLI 不内置任何 client_secret。
  怀疑泄露时执行对应平台的 `logout --purge-profile` 并让用户在平台改密码（YouTube 同时去 Google 账号撤销授权）。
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
- **YouTube 默认浏览器只读**：复用用户亲自登录的 Studio 同源只读接口（`creator/get_creator_channels`、
  `creator/list_creator_videos`、频道 About 的 `ytInitialData`），串行 ≥250ms，401 清除本机会话并返回 NEED_LOGIN，
  403/429 → RISK_BLOCKED；页面内使用 Studio 自己的 SAPISIDHASH 和 cookie，不绕过验证码/两步验证。浏览器只读接口不是公开
  Data API，可能随 Studio 改版失效。`--oauth` 才走 Google 官方 OAuth 2.0 + YouTube Data API v3；
  串行请求 ≥250ms；写接口（建上传会话/设封面/横幅/频道更新）只提交一次，仅 401 自动刷新令牌后重试一次；
  403/429 配额或频率限制 → `RISK_BLOCKED` 立即停止，不重试；需要代理时由用户设置 `https_proxy` 环境变量。
  YouTube 官方 API **不支持**修改频道主名称与头像，命令会返回 `UNSUPPORTED`，如实告诉用户去 YouTube Studio 手动改，不要谎称成功。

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
| `kinsliy-cli toutiao works [--json] [--limit 条数] [--since YYYY-MM-DD] [--type all\|1\|3]` | 作品列表及单篇数据（默认合并图文+微头条，按发布时间倒序；`--since` 按发布日期过滤；`--type 1` 只要图文、`3` 只要微头条） |
| `kinsliy-cli toutiao fans [--json]` | 粉丝数 |
| `kinsliy-cli toutiao income [--json]` | 收益（元） |
| `kinsliy-cli toutiao profile [--json]` | 账号资料：名字/头像/简介/分类 ID/粉丝/所在地/创作天数（只读） |
| `kinsliy-cli toutiao profile-update --description <≤70字简介> [--category <分类名>] [--confirm] [--json]` | 改简介/内容分类（低频，平台限每月次数）：**默认只预览当前值/目标值/剩余修改次数**，加 `--confirm` 才在官方账号设置页点保存；分类名如 生活/美食/情感/职场/三农 |
| `kinsliy-cli toutiao health [--json]` | 账号健康：信用分/违规记录/低质标记/创作者等级与升级进度/权益/微头条与文章发布限制（只读） |
| `kinsliy-cli toutiao comments [--json] [--limit 条数] [--offset 偏移]` | 评论列表（只读，不提供自动回复/删除，防风控） |
| `kinsliy-cli toutiao publish-micro (--text 文案 [--image 图] [--topic 话题] \| --pack 目录) [--ai] [--first] [--dry-run] [--allow-duplicate] [--force-clear] [--json]` | 发微头条：文案 + 1 图（可选）+ 话题（自动补 `#话题#`）+ 作品声明。发布前查健康+同内容重复；真实浏览器填页，**只点一次「发布」**，列表核实。草稿清空按 ProseMirror `data-placeholder` 判断，不再把空编辑器占位文案当旧稿；`--force-clear` 可跳过文字误判但旧图必须 0、后续正文校验仍拦截旧文案。图片上传会等控件/新图+抽屉关闭，失败重试一次 |
| `kinsliy-cli toutiao publish-article --title <2~30字> --text <正文> --image 图 --image 图 [--cover 图] [--topic 话题] [--ai] [--first] [--dry-run] [--allow-duplicate] [--json]` | 发图文文章：标题+正文（或 `--text-file`）+2~3 图+封面+AI/首发声明；发布前健康+同标题重复；只点一次「预览并发布」再「确认发布」并用列表/作品管理页核实。`--pack 目录` 可用 `title.txt`/`text.txt`/`images/` 或 `meta.json`；meta 图片路径相对 pack 解析，空/无效时回退扫描 `images/` |

头条发布注意：
- 先 `--dry-run` 验证填写（不提交），再正式发；正式发布只提交一次，不重试。
- 返回 `verified:false`（已点过发布但列表暂未核实）时，**绝对不要立刻重跑发布**，先 `toutiao works --limit 5` 或到后台确认。
- 报 `RISK_BLOCKED`（账号健康/发布受限/风控提示）时停止，不要换着花样重试。
- 新发出的图文可能处于「审核中」（审核通过后自动变为已发布）；报错带 `stage: "draft"` 表示页面旧草稿清不掉、为防止混入旧内容主动停止，需人工到发布页清草稿后再试。
- 发布走真实浏览器官方发布页（Playwright 填表），不逆向签名、不直接拼发布请求；`--pure-api` 只影响只读接口取数。

### 微信公众号（gzh，真实浏览器会话内同源接口取数）

| 命令 | 作用 |
|---|---|
| `kinsliy-cli gzh login [--wait 秒] [--json]` | 扫码登录公众号（扫码时手机上要选**公众号**账号，不是小程序） |
| `kinsliy-cli gzh logout [--purge-profile]` | 退出登录 / 删除本机凭据 |
| `kinsliy-cli gzh status [--json]` | 登录状态与公众号名 |
| `kinsliy-cli gzh stats [--json] [--force] [--ttl 秒] [--days 天数] [--jsonl]` | 昨日数据；`--days 7` 返回最近 7 个完整自然日 `trend[]`（fans/newFans/unfollows/netFans/reads/shares/collections）；`--jsonl` 每日一行供台账 |
| `kinsliy-cli gzh fans [--json] [--force]` | 粉丝数（累计关注人数） |
| `kinsliy-cli gzh reads [--json] [--force]` | 昨日阅读人数（UV） |
| `kinsliy-cli gzh works [--json] [--jsonl] [--limit 条数]` | 已发表作品：kind（article/pic）/kindLabel、标题、阅读、分享、点赞 likes、在看 wows、朋友圈点赞 momentLikes、评论、发布时间、链接（默认 10 条，最多 20；已删除过滤）；collections 接口未返回固定 null。`--jsonl` 每行一篇 |
| `kinsliy-cli gzh drafts [--limit 条数] [--type all\|article\|pic] [--id 草稿ID] [--json]` | 只读检查草稿箱：逐张读取详情，返回真实图片数（share_imageinfo）、bodyImageCount、remainingPlaceholders、wordCount、段落数、封面、时间、check。kind 以详情正文重判（0 图坏贴图被平台放进 article 页签也会纠正为 pic，check.ok=false）。不改草稿 |
| `kinsliy-cli gzh draft-show --id 草稿ID [--json]` | 直接读单张草稿详情，不受最近 20 条限制；返回图片数/正文 img 数/字数/封面/check |
| `kinsliy-cli gzh draft-delete --id 草稿ID --confirm [--json]` | 删除单张草稿：不加 `--confirm` 只返回确认提示（退出码 2）；加后只提交一次并回读确认 `verified:true`；不要删非测试/非用户明确要求的草稿 |
| `kinsliy-cli gzh profile [--json]` | 公众号资料：名称/微信号(gh_)/简介/头像 URL/是否认证/粉丝数（包装对齐用） |
| `kinsliy-cli gzh health [--json]` | 违规记录、警告、原创声明状态，另加 operations：草稿数、今日已发表/更改草稿数、流量主条件与当前粉丝。门槛接口未返回，不猜测差额 |
| `kinsliy-cli gzh income [--json]` | 流量主状态与收益；未开通时返回未满足条件（实名认证、粉丝数） |
| `kinsliy-cli gzh draft --title <标题> (--content <正文> \| --content-file <文件>) [--image 图]... [--cover 图 \| --cover-index N] [--author 作者] [--abstract 摘要] [--dry-run] [--idempotency-key key] [--allow-duplicate] [--json]` | 新建图文草稿：`{{image:1}}` 原位插图（未引用图补文末）、`--cover` 独立封面、`--dry-run` 预检、标题查重、`--idempotency-key` 幂等。`--cover-index` 按**正文显示顺序**（不是 --image 输入顺序）；保存后回读 `remainingPlaceholders`，残留给 `DRAFT_PLACEHOLDER_REMAINING` + token/未替换图片序号，图片不足 `DRAFT_IMAGES_MISSING`，数量够但正文 img 数不符 `DRAFT_IMAGE_COUNT_MISMATCH`；error 带 stage/timings/截图 |
| `kinsliy-cli gzh publish-pic (--image 图)... [--text 短文] [--title 标题] [--wait 秒] [--draft-only] [--dry-run] [--idempotency-key key] [--allow-duplicate] [--json]` | 小绿书贴图：1~20 图+短文；`--draft-only` 只存草稿、`--dry-run` 预检、幂等/查重同 draft。保存前必须等**每张** `.image-selector__bottom-list-item` 的 loading 消失且背景为真实图片 URL（不是只等数量/HTTP 200）；未就绪 `IMAGE_UPLOAD_FAILED` stage=upload。保存后 `share_imageinfo` 仍缺图会按 upload 报错并自动删除本次刚建坏草稿；未要求扫码拦截 `SCAN_NOT_TRIGGERED` |

`gzh draft` / `gzh publish-pic` 的编辑器加载慢（前端 bundle 8MB+，实测可超 75 秒）：CLI 最长等 150 秒×2 次；
只是加载超时返回 `EDITOR_LOAD_TIMEOUT` / `EDITOR_LOAD_FAILED`（不是 `RISK_BLOCKED`，不要换模式绕行，稍后再试）。
保存/核验失败时看 `error.stage`、`timings`、`editorScreenshot`；编辑器会自动保存，失败返回如果带
`draftId` + `autoSaved:true`，说明平台已经落了一张草稿，先 `gzh drafts --id` 检查/必要时 `draft-delete --id --confirm`，
不要盲目重跑。`DUPLICATE` 时先读取返回的已有 `draftId`；确认是另一篇才加 `--allow-duplicate`。
通用错误字段：`error.stage`、`error.screenshot`（或 gzh 的 `editorScreenshot`）和 `error.timings`；失败先看 stage 再判断是否可重试。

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
| `kinsliy-cli baijiahao status [--json]` | 登录状态与百家号昵称；接口/页面内 fetch 超时返回 `TIMEOUT`（`riskBlocked:false`，可稍后重试），只有 403/429/安全验证才是 `RISK_BLOCKED` |
| `kinsliy-cli baijiahao stats [--json] [--force] [--ttl 秒]` | 总览：粉丝数/阅读量/昨日收益/本月收益（当前账号无明细子端，先用首页总览） |
| `kinsliy-cli baijiahao works [--json] [--limit 条数]` | 近期作品（图文/动态）及状态、阅读、互动数据 |
| `kinsliy-cli baijiahao fans [--json] [--force]` | 粉丝数 |
| `kinsliy-cli baijiahao income [--json] [--force]` | 昨日收益 / 本月收益 |
| `kinsliy-cli baijiahao health [--json]` | 信用分/警告/权益 + 发布前健康检查。新账号信用分页面显示「暂无信用分记录」时返回 `credit.score=null, scoreStatus:"not_generated"` 并明确说明「不是 0 分，账号正常且无违规不影响发布」 |
| `kinsliy-cli baijiahao publish-dynamic --content <文案> --image <图> [--topic 话题]... [--ai-declare] [--dry-run] [--json]` | 发动态：文案 + 1~9 图 + 话题（未传时自动从 `#话题#` 解析）+ AI 创作声明；发布前健康检查、只提交一次、发布后核实 |
| `kinsliy-cli baijiahao publish-article --title <标题≤20字> --content <正文> --image <图>... [--cover 图] [--abstract 摘要] [--topic 话题]... [--category ID] [--ai-declare] [--draft] [--dry-run] [--json]` | 发文章：标题 ≤20 字 + 正文（纯文本/HTML/`--content-file`）+ 2~3 图 + 封面（默认首图）；`--draft` 只存草稿；发布前健康检查、只提交一次、发布后核实 |
| `kinsliy-cli baijiahao delete <作品ID> --type article\|dynamic --confirm [--json]` | 单条删除：`article` = 图文/文章/草稿，`dynamic` = 动态；默认只预览（`CONFIRM_REQUIRED` 退出码 2），加 `--confirm` 才调用对应删除接口；只提交一次不自动重试，之后查作品列表核实（`deleted/verified/listed_before/listed_after`）。`verified=false` 不要立刻重跑删除，先到后台确认 |

### YouTube（youtube，默认浏览器普通登录只读；上传/改资料/旧 OAuth 用 `--oauth`）

| 命令 | 说明 |
| --- | --- |
| `kinsliy-cli youtube login [--wait 秒] [--relogin] [--json]` | **默认浏览器登录（只读）**：打开本机 Chrome 的 YouTube Studio 登录页，用户用 Google 账号正常登录（验证码/两步验证由用户完成）；stderr 发 `browser_opened` / `logged_in` / `need_login`，成功后保存 `profiles/youtube/session.json`（0600）。不需要 Google Cloud/OAuth 客户端 |
| `kinsliy-cli youtube logout [--oauth] [--purge-profile] [--json]` | 默认清除浏览器会话（不退出 Chrome 的 Google 账号）；`--oauth` 清官方令牌；`--purge-profile` 删除整个 `profiles/youtube` |
| `kinsliy-cli youtube status [--json] [--oauth]` | 默认验证浏览器会话并返回频道名/频道 ID/handle/`readonly:true`/`authMode:"browser"`（未登录退出码 4） |
| `kinsliy-cli youtube stats [--json] [--force] [--ttl 秒] [--oauth]` | 默认 Studio `get_creator_channels`：订阅者 / 总观看（含 Shorts）/ 公开视频数；`shorts_views` 浏览器模式固定 `null` 并带 warning（非 0） |
| `kinsliy-cli youtube works [--json] [--limit 条数] [--id <视频ID或链接>] [--oauth]` | 默认 Studio `list_creator_videos`：上传列表（含 Shorts、私有/不公开/草稿，默认 20 最大 500）或 `--id` 在最近 500 条上传中查单条；`--id` 不在范围内返回 `VIDEO_NOT_FOUND` |
| `kinsliy-cli youtube profile [--json]` | 默认浏览器只读：Studio 统计 + 频道 About 页 `ytInitialData` 的 title/description/avatar/banner/keywords/country；`defaultLanguage` 暂为 `null` |
| `kinsliy-cli youtube upload ... [--dry-run]` | **仅 `--oauth` 官方 API 模式**（先 `youtube login --oauth`）。浏览器只读会话跳过上传会报 `BROWSER_READONLY`；`--dry-run` 仍可在本地预检。上传规则同旧版：默认 `unlisted`、断点续传、SHA-256 幂等 |
| `kinsliy-cli youtube setup ...` | **仅 `--oauth` 旧模式**的一次性配置向导：Google Cloud 建项目/启用 Data API v3/同意屏幕 In production/TV 客户端；浏览器只读模式不需要 |
| `kinsliy-cli youtube login --oauth [--readonly] [--wait 秒] [--relogin] [--json]` | 旧官方 OAuth 设备码/loopback 登录；仅上传/资料更新/兼容旧会话时使用。`--readonly` 为旧 OAuth 只读 scope |
| `kinsliy-cli youtube profile --description 简介 ... [--dry-run] [--confirm] [--json]` | 更新频道资料：**仅 `--oauth`**，必须先 `youtube login --oauth`；需用户明确确认后加 `--confirm`，更新后复核 |

YouTube 默认浏览器只读模式的边界：`upload` 与 `profile` 更新不支持（`BROWSER_READONLY`）；`works --id` 只查最近 500 条上传；
`stats.shorts_views=null`（不是 0）；`profile.defaultLanguage=null`、`country` 为页面显示的本地化名称；Studio 页面接口变化可能失效。
官方 OAuth 仍然局限：频道主名称与头像无可改 API（`UNSUPPORTED`），须去 YouTube Studio 手动修改；自 2026-11-02 起未审计 API 项目上传的视频不再强制锁私密。

### 知乎（zhihu，只读，0.2.5 起）

| 命令 | 说明 |
| --- | --- |
| `kinsliy-cli zhihu login [--wait 秒] [--json]` | 知乎 App 扫码登录（截图交用户扫），成功保存 profiles/zhihu 会话 |
| `kinsliy-cli zhihu logout [--purge-profile] [--json]` / `status [--json]` | 登出 / 登录状态与账号名（未登录退出码 4） |
| `kinsliy-cli zhihu stats [--json]` | 粉丝/关注/回答/文章/获赞，缺失字段 null+warning 不编造 |
| `kinsliy-cli zhihu works [--limit 条] [--json]` | 自己的回答+文章列表（标题/链接/时间/赞同数） |
| `kinsliy-cli zhihu search <关键词> [--limit 条] [--json]` | 搜索问题/回答/文章（标题/摘要/链接/作者/赞同数，source 标注 api/dom） |

只读：不发文、不点赞、不关注；风控/验证码页停下报 RISK_BLOCKED 不绕过。已纳入 `status --all`。

### X / Twitter（x，只读，0.2.14 起）

| 命令 | 说明 |
| --- | --- |
| `kinsliy-cli x post <帖子链接> [--json]` | 官方 oEmbed 解析单帖（免费无需认证；长文帖只返回 t.co 链接） |
| `kinsliy-cli x search <关键词> [--limit 10] [--json]` | 官方 API v2 recent search；需环境变量 `X_BEARER_TOKEN`（开发者账号+预付 credits，约 $0.005/帖，无免费档）；无 token 退出码 4 NEED_CONFIG 并给成本预估 |
| `kinsliy-cli x search <关键词> --free [--limit 5] [--json]` | 免费后端（0.2.16 起，不需 token）：FxEmbed/You.com/Exa/Tavily 搜索索引并行+FxEmbed 补正文，去重输出 source/legs/warnings；全腿失败退出码1 FREE_SEARCH_UNAVAILABLE；`X_FREE_LEGS` 关腿。免费腿常被上游限流（429/503），如实报 legs 不重试 |
| `kinsliy-cli x status [--check] [--json]` | oEmbed 可用性/API 是否已配置（只报布尔）/成本与免费搜索说明 |

不登录、不抓 x.com 页面、不用镜像站/Nitter/他人登录态；429/403 立即停报 RISK_BLOCKED。token 永不打印/落盘。另 0.2.13 起：`stats best-time` 最佳发布时间、`topics keywords --titles <文件>` 标题词频/长尾词。
### 抖音创作者中心（douyin，只读先行，0.2.15 起）

| 命令 | 说明 |
| --- | --- |
| `kinsliy-cli douyin login [--wait 秒] [--json]` | 打开 creator.douyin.com 截图二维码等扫码（同手机号多账号时选目标账号），成功保存 profiles/douyin 会话 |
| `kinsliy-cli douyin logout [--purge-profile] [--json]` / `status [--json]` | 登出 / 登录状态、accountName 昵称与 douyinId 抖音号（识别不到 null+warning 不猜，未登录退出码 4） |
| `kinsliy-cli douyin stats [--json]` | 粉丝/关注/作品数/总获赞，缺失 null+warning |
| `kinsliy-cli douyin works [--limit 条] [--json]` | 历史作品列表（id/标题/时间/播放/点赞/评论/分享/链接，默认10最多50） |
| `kinsliy-cli douyin publish-video|publish-pic [--json]` | 预留：返回 NOT_IMPLEMENTED，只读阶段不上传不发布 |

只读：不发布、不点赞、不关注。接口为候选路径防御式解析，登录实测后校准；风控/验证码停下报 RISK_BLOCKED 不重试。已纳入 `status --all` 与 platforms。

### 微信表情开放平台（sticker，0.2.17 起）

| 命令 | 说明 |
| --- | --- |
| `kinsliy-cli sticker login [--timeout 秒] [--json]` | sticker.weixin.qq.com 扫码登录，保存 profiles/sticker 会话（二维码截图交用户扫） |
| `kinsliy-cli sticker logout [--purge-profile] [--json]` / `status [--json]` | 登出 / 登录状态、艺术家名称与审核状态、赞赏/付费开通状态（未登录退出码 4） |
| `kinsliy-cli sticker works [--json]` / `stats [--json]` | 作品列表（专辑 ID/名称/状态/下载/发送/赞赏）/ 汇总；付费结算待付费开通后核对（null+warning） |
| `kinsliy-cli sticker upload --pack <目录> [--dry-run] [--draft] [--json]` | 成品包本地校验（pack.json+主图/缩略图/周边图规格）；非 dry-run 真实填投稿表单保存草稿，幂等防同名重复，默认不提交审核 |
| `kinsliy-cli sticker submit --album <ID或名称> --yes [--json]` | 提交专辑审核（必须显式 --yes，只提交一次，回读作品状态核验） |

实名/绑卡/提现等本人环节返回 NEED_MANUAL（退出码 6）交用户。主图上传走平台 uploadmedia，频率贴近真人；遇风控/限流停下报告不盲目重试。艺术家资料未完整时赞赏无法开启（投稿不阻塞）。

### 公众号评论/标题/发表（0.2.11-0.2.12 起）

| 命令 | 说明 |
| --- | --- |
| `kinsliy-cli gzh comments [--limit 条] [--json]` | 公众号留言只读（comments inbox 已含 gzh） |
| `kinsliy-cli titles analyze [--platform gzh] [--json]` | 标题结构与发布时间分析 |
| `kinsliy-cli gzh publish --draft-id <id> --yes-auto` | 自动发表（默认不用；平台强制管理员扫码，扫码等待+核验+幂等） |

### 评论/追踪/分析（0.2.9-0.2.10 起）

| 命令 | 说明 |
| --- | --- |
| `kinsliy-cli comments inbox [--platforms toutiao,youtube,gzh,baijiahao] [--limit 条] [--json]` | 评论只读汇总；头条可用，YouTube 需 force-ssl 授权范围，公众号/百家号接口待侦察（supported:false） |
| `kinsliy-cli watch add --platform zhihu --keyword <词>` / `watch list` / `watch run` / `watch remove --id <id>` | 竞品/选题追踪：知乎搜索与热榜过滤，只报新增条目 |
| `kinsliy-cli stats analyze [--ledger <文件>] [--json]` | stats 台账离线分析：各平台指标首末差值/最大值/样本数 |

### 队列/收益/合规（0.2.8 起）

| 命令 | 说明 |
| --- | --- |
| `kinsliy-cli toutiao queue add --pack <目录>` / `queue list` / `queue publish-next [--dry-run]` / `queue remove --id <id>` | 头条微头条待发队列：add 校验+防重，publish-next 只发最旧一条，失败标记不重试 |
| `kinsliy-cli income --all [--platforms toutiao,gzh,youtube] [--json]` | 各平台收益/指标串行汇总，单平台失败不中断，未返回金额 null 不编造 |
| `kinsliy-cli pack validate --strict` | 合规预检：荐股理财/政治敏感/医疗功效/引流词命中默认 warning，--strict 升 error |

### 热榜（hot，0.2.7 起，只读聚合）

| 命令 | 说明 |
| --- | --- |
| `kinsliy-cli hot [--boards toutiao,zhihu,weibo,baidu,douyin,wechat] [--limit 条] [--no-cache] [--json]` | 今日热榜（tophub.today）六榜聚合，默认每榜 20 条，10 分钟本地缓存；单榜失败不中断（退出码 1），未知榜退出码 2。选题用，发布前仍须过滤敏感话题 |

### 运营效率（0.2.6 起）

| 命令 | 说明 |
| --- | --- |
| `kinsliy-cli pack validate --pack <目录> [--type gzh-article\|gzh-pic\|toutiao-micro\|toutiao-article] [--json]` | 离线校验内容包（标题/正文/图片数量格式大小/`{{image:N}}` 占位符/封面）；有 error 级 issue 退出码 2（`PACK_INVALID`），仅 warning 退出码 0 |
| `kinsliy-cli gzh draft-pack --pack <目录> [--dry-run] [--json]` | 内容包一键存公众号草稿（只存草稿绝不发表，复用查重/幂等/回读核验）；`--dry-run` 只校验不登录不保存 |
| `kinsliy-cli gzh drafts verify [--limit 条] [--json]` | 批量核验草稿箱（图片数/封面/占位符残留），逐篇报告坏草稿，只读不删除 |
| `kinsliy-cli stats snapshot [--out <ledger.jsonl>] [--platforms toutiao,gzh] [--json]` | 串行采集各平台 stats 追加一行台账（默认数据目录 `stats-ledger.jsonl`），单平台失败不中断；有失败退出码 1 但台账照写 |

### 全平台巡检与图片（0.2.3 起）

| 命令 | 说明 |
| --- | --- |
| `kinsliy-cli status --all [--platforms toutiao,gzh] [--json]` | 一次汇总五平台登录状态：`data.platforms[]` 每项 `{id,ok,loggedIn,account?,error?}` + `summary{total,loggedIn,needLogin,errors}`；任一需登录退出码 4 但仍输出全部，纯错误 1，全正常 0。定时任务开工先跑这个 |
| `kinsliy-cli image cover --in <图> --out <图> --ratio 2.35:1\|1:1\|3:4\|16:9 [--width px] [--json]` | 本地离线中心裁剪封面图，输出 JPG，`data:{path,width,height,size}` |
| `kinsliy-cli image compress --in <图> --out <图> --max-kb <n> [--json]` | 本地离线压缩到不超过 n KB（降质量/缩尺寸），压不到退出码 1 并说明最小可达大小 |

### 卡片图（card，本地离线渲染，不登录不联网）

> 0.2.2 起可用；旧版本先 `npm i -g kinsliy-cli@latest` 更新。

| 命令 | 说明 |
| --- | --- |
| `kinsliy-cli card render --spec <json文件> --out <目录> [--json]` | 按 spec 逐张渲染 900x1200 JPG 卡片图（小绿书/贴图用），输出 `card-1.jpg`、`card-2.jpg`…，同名幂等覆盖 |

spec 格式：`{theme:{c1,c2}, footer, cards:[{kicker,title,big,body}]}`；`c1/c2` 支持 `"#rrggbb"`/`"#rgb"` 十六进制字符串或 `[r,g,b]` 数组；`kicker/title/big/body` 为字符串（支持 `\n`，big/body 可为空但不能缺字段）。样式固定：渐变底色+装饰圆、白字大标题、白色圆角信息面板、大数字、页码 `n/N`、底部 footer，字体 NotoSansCJK。
成功 `--json`：`{ok:true,command:"card.render",data:{files:[{path,width,height,size}],count}}`。
错误：spec 缺字段/格式不对退出码 2（`USAGE`，指出字段）；字体缺失/浏览器不可用/文本溢出退出码 1（`CARD_RENDER_FAILED`，溢出指出第几张与字段，绝不静默截断、不输出截断图）。渲染后仍须人工/AI 看图核验无错字无溢出再用于发布。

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

所有命令都支持 `--json`（help/version/doctor/platforms/config 以及 toutiao / gzh / miniapp / baijiahao / youtube
全部子命令；completion 输出脚本本身，`completion bash --json` 返回信封里带 script）。
统一信封结构，字段名英文且稳定：

- 成功：`{"ok":true,"command":"toutiao.stats","data":{...}}`，退出码 0
- 失败：`{"ok":false,"command":"toutiao.status","error":{"code":"NEED_LOGIN","message":"中文说明","qrScreenshot":"<路径>"}}`
- `--json` 时 stdout 只有这一份 JSON，可整体 `JSON.parse`；进度/日志走 stderr
  （扫码 login 的 `qr` 事件在 stderr；YouTube 设备码 login 的 `device_code`（含 `verificationUrl`、`userCode`、`expiresIn`）/ `logged_in` / `need_login` 事件在 stderr，`--loopback` 才是 `auth_url` 事件；最终结果信封在 stdout）。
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

YouTube 示例（占位值）：

```json
{"ok":true,"command":"youtube.setup","data":{"platform":"youtube","saved":true,"clientConfigured":true,"clientFile":"/Users/me/.kinsliy-cli/profiles/youtube/client.json","clientId":"xxx.apps.googleusercontent.com","links":{"consent":"https://console.cloud.google.com/apis/credentials/consent","api":"https://console.cloud.google.com/apis/library/youtube.googleapis.com"},"consentReminder":"OAuth 同意屏幕 Testing 状态 refresh token 7 天过期，请点 Publish app 切到 In production。","next":"kinsliy-cli youtube login"}}
{"ok":true,"command":"youtube.login","data":{"platform":"youtube","flow":"device","loggedIn":true,"alreadyLoggedIn":false,"account":"频道名","channelId":"UCxxxx","readonly":false,"scopes":["https://www.googleapis.com/auth/youtube"],"missingScopes":[],"refreshTokenMissing":false}}
{"ok":true,"command":"youtube.stats","data":{"platform":"youtube","cached":false,"throttled":false,"fetchedAt":"2026-01-01T00:00:00.000Z","channelId":"UCxxxx","account":"频道名","dataDate":"2026-01-01","metrics":{"subscribers":1234,"views":56789,"videos":3,"shorts_views":null},"shortsPeriod":null,"warnings":[{"field":"shorts_views","code":"ANALYTICS_SCOPE_NOT_SUPPORTED","message":"设备码登录不支持 Analytics scope，shorts_views 为 null（不等于 0）；总观看 views 已含 Shorts，单条播放量用 works 查"}]}}
{"ok":true,"command":"youtube.upload","data":{"platform":"youtube","uploaded":true,"duplicate":false,"resumed":false,"videoId":"dQw4w9WgXcQ","title":"标题","privacyStatus":"unlisted","isPublic":false,"url":"https://youtu.be/dQw4w9WgXcQ","thumbnailSet":true,"processingStatus":"succeeded","verified":true}}
{"ok":false,"command":"youtube.upload","error":{"code":"UPLOAD_INTERRUPTED","message":"上传在 8388609 字节处中断：…断点已保存…重新运行同一条 upload 命令会从断点续传，不会重复上传。","resumable":true},"data":{"platform":"youtube"}}
{"ok":false,"command":"youtube.upload","error":{"code":"READONLY_LOGIN","message":"当前是只读授权（youtube.readonly），不能上传视频…"},"data":{"platform":"youtube"}}
{"ok":false,"command":"youtube.profile","error":{"code":"CONFIRM_REQUIRED","message":"更新频道资料属于对外可见操作，需要加 --confirm 确认…"},"data":{"platform":"youtube","channelId":"UCxxxx","changes":[{"field":"description","from":"旧简介","to":"新简介"}]}}
```

字段说明：
- `youtube.stats.metrics`：`subscribers`（订阅者，YouTube 按三位有效数字取整）、`views`（总观看，**已包含 Shorts 播放**）、`videos`（公开视频数）、`shorts_views`（**固定为 `null`**：Google 设备码流程不支持 `yt-analytics.readonly`，CLI 不请求 Analytics；看 `warnings`，不要把 null 当 0；单条 Shorts 播放用 `youtube works` 的 `views`）。`shortsPeriod` 为 `null`。
- `youtube.works`：列表返回 `{channelId,account,totalUploads,limit,works[]}`；`--id` 返回 `{video}`（含 `description`、`embeddable`、`madeForKids`；列表里只有 `descriptionPreview`）。`likelyShort` 仅按 `durationSeconds ≤ 180` 估算，非官方分类。
- `youtube.upload`：`uploaded:true` 新上传；`duplicate:true` 同一频道同一文件（SHA-256 相同）此前已上传，未重复上传（`thumbnailSet:true` 表示封面已设置/补齐）；`resumed:true` 表示本次从断点续传完成；默认 `privacyStatus:"unlisted"`、`isPublic:false`，只有 `--public` 才 `public`。
- `youtube.profile`：查询返回 `{profile:{channelId,title,description,handle,avatarUrl,avatar,bannerUrl,keywords,keywordsList,country,defaultLanguage,localizations,statistics,uploadsPlaylistId}}`；更新返回 `{updated:true,changes,steps,bannerUrl,verified,checks,profile,warnings}`；未确认返回 `CONFIRM_REQUIRED`（退出码 2）并带 `changes`/`plan`；部分步骤失败返回 `error.code:"API_ERROR"` 且 `data.applied`/`data.partial:true`（已生效步骤不自动回滚）；无变化返回 `updated:false,noChanges:true`。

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
   - 头条 / 公众号 / 小程序 / 百家号登录成功后都会自动删除该平台的登录二维码截图（包括该平台此前遗留的登录截图）；超时则保留截图供用户继续扫，但同样不要重复运行 login。发布确认类二维码仍保留供本人扫码。

### YouTube 登录流程（默认浏览器只读；官方 OAuth 仅用于 `--oauth` / 上传 / 资料更新）

#### 默认：浏览器普通登录（无需 Google Cloud）

1. 先跑 `kinsliy-cli youtube status --json`：退出码 0 = 浏览器会话有效，可直接 `stats/works/profile`；退出码 4 = 未登录/会话失效。也可加 `--oauth` 检查旧官方会话。
2. 需要登录时用后台方式跑 `kinsliy-cli youtube login --json`（默认等 300 秒，可加 `--wait`）。stderr 会立即发 `{"event":"browser_opened","platform":"youtube","url":"https://studio.youtube.com/","waitSeconds":300}`；这会在本机打开**可见的 Chrome 登录窗口**。
3. **请用户在这个 Chrome 窗口里用 Google 账号正常登录 YouTube**（验证码/两步验证由用户自己操作）。不要向用户索要密码，也不要尝试代填；不要重复运行 `login`（会另开窗口/使等待混乱）。用户登录完成后 CLI 会自动检测，emit `logged_in`，并写入 `~/.kinsliy-cli/profiles/youtube/session.json`（0600）。最终 stdout 信封 `data.flow:"browser"`、`authMode:"browser"`、`loggedIn:true`、`readonly:true`。
4. 成功后依次验证：`youtube status --json`（应有 `authMode:"browser"`、频道名、`readonly:true`）→ `youtube stats --json`（`shorts_views:null` 属正常）→ `youtube works --json --limit 5` → `youtube profile --json`。
5. 浏览器会话默认只读。不要跑 `upload` 或带更新参数的 `profile`（会返回 `BROWSER_READONLY`）；上传/改资料必须另走 `--oauth`，并需用户确认要改的内容（更新资料仍要 `--confirm`）。
6. 浏览器会话失效时 `status` 返回 `NEED_LOGIN`（退出码 4）并清除本机会话；重新 `youtube login` 即可（`--relogin` 强制换号）。默认 `logout` 只清本机浏览器会话，不会退出用户的 Google 账号。

#### 官方 OAuth 模式（仅 `youtube login --oauth`，上传/改资料/旧兼容）

1. 先 `kinsliy-cli youtube setup --json` 看 `clientConfigured`；未配置时把 `youtube setup --json` 返回的 Google Cloud 分步深链发给用户（建项目、启用 YouTube Data API v3、同意屏幕切 **In production**、创建 TV 类型客户端），再用 `youtube setup --client-id ... --client-secret ...` 或 `--client-file` 保存到 `client.json`（0600，只做一次）。
2. 跑 `kinsliy-cli youtube login --oauth --json`：默认设备码，stderr 发 `device_code`（含 `verificationUrl`、`userCode`）/ `logged_in` / `need_login`，把链接和设备码发给用户；`--readonly` 只申请只读 scope，`--loopback` 为桌面客户端高级选项。
3. 官方 OAuth 成功后 `readonly:false` 才可上传/改资料；`--readonly` 时写操作返回 `READONLY_LOGIN`，需用户同意后 `login --oauth --relogin`（可加 `--readonly` 保持只读）。令牌过期会自动刷新；若 7 天失效，检查同意屏幕是否仍在 Testing 并要求切 In production。
4. 上传前先 `youtube upload <文件> --dry-run --json` 预检；**用户没有明确要求公开时不要加 `--public`**（默认 `unlisted`）。成功后如实汇报 `videoId`、`privacyStatus`、`url`、`thumbnailSet`、`verified`；`UPLOAD_INTERRUPTED`（`resumable:true`）时按原命令重跑续传。
5. `youtube profile` 更新必须先向用户确认，再 `--confirm`；头像与主名称官方 API 不支持（`UNSUPPORTED`），如实告知去 YouTube Studio 手动改。

## 安全红线（与开头「风控与安全」一致）

- 登录态文件 `~/.kinsliy-cli/profiles/<平台>/session.json`（可用 `KINSLIY_CLI_HOME` 覆盖）
  含有效会话 cookie（0600），**永不读取、列出、复制、打印或把内容发给用户**；
  只用于 `storageState` 恢复登录态（浏览器会话或 `--pure-api` 上下文）。
- 只操作用户自己的账号；登录、验证码、安全验证失败时停下来问用户，不重试轰炸、不绕过验证。
- 百家号发布属于对外可见操作：发布前必须用户明确要求，先看 `health`，`--dry-run` 预检，发布只提交一次、不自动重试；测试发布后及时用 `baijiahao delete <作品ID> --type article|dynamic --confirm` 单条删除并核实列表（删除同样只提交一次，不加 `--confirm` 不删）。
- 公众号：`draft` 只存草稿、不发表；`publish-pic` 到了管理员扫码确认就把截图发用户、由用户本人扫码，扫码事件在 `--json` 模式下是 stderr 的 `scan_required` 事件（带 `screenshot` 路径）；出现 `NEED_LOGIN`（退出码 4，编辑器登录态失效）按登录流程处理；测试草稿用完清理。
- YouTube：OAuth 令牌（`profiles/youtube/oauth.json`）、`client.json`（含 client_secret）、`uploads.json` 与 `upload-sessions/` 永不读取/打印/外传；不索要 Google 账号密码（密码只在 Google 授权页输入），设备码与验证链接只发给账号本人；上传默认不公开，只有用户明确要求才加 `--public`；`profile` 更新必须 `--confirm` 且先经用户确认；配额/频率 `RISK_BLOCKED` 立即停止不重试；`UNSUPPORTED`（头像/频道主名称）如实告知，不谎称成功。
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
- YouTube `login --oauth` 报 `CLIENT_CONFIG_MISSING`：还没配置 OAuth 客户端。跑 `kinsliy-cli youtube setup --json` 把深链向导发给用户（只需配一次：
  启用 YouTube Data API v3、同意屏幕切 **In production**、建「电视和受限输入设备」客户端），再 `youtube setup --client-id ... --client-secret ...` 保存；CLI 不内置也不分发 client_secret。
- YouTube 授权 7 天后就失效（每周重登）：Google Cloud OAuth 同意屏幕停在 Testing，refresh token 只有 7 天有效期；引导用户在
  `https://console.cloud.google.com/apis/credentials/consent` 点「Publish app」切到 `In production` 后重新 `login --relogin`。
- YouTube 默认浏览器会话跑 `upload` 或带更新参数的 `profile` 报 `BROWSER_READONLY`：浏览器模式本次仅支持只读；要向用户说明上传/资料更新需 `youtube login --oauth`（官方 API）。
- YouTube `login --oauth` 后 `upload` 或 `profile` 报 `READONLY_LOGIN`：当前是 `--readonly` 只读登录。向用户确认需要写权限后跑 `kinsliy-cli youtube login --oauth --relogin`（去掉 `--readonly`）重新授权。
- YouTube `login --oauth` 报 `unauthorized_client` 或「电视和受限输入设备」提示：client 类型建错了（建了 Desktop/Web），按 `youtube setup` 深链建 TV 类型客户端。
- YouTube `login` 报 `NO_CHANNEL`：该 Google 账号没有 YouTube 频道，换有频道的账号重新 `login --relogin`。
- YouTube 网络失败（`NETWORK_ERROR` / 请求超时）：若在需代理的环境，让用户设置 `https_proxy`（如 `http://127.0.0.1:7890`）后重试；
  不要循环重试。
- YouTube `stats` 的 `shorts_views` 为 `null`：正常现象。浏览器只读模式和设备码 OAuth 都没有单独取 Analytics 的 Shorts 合计，
  `shorts_views` 固定为 null（不等于 0）；总观看 `views` 已含 Shorts，单条 Shorts 播放量用 `youtube works --json` 查看。如实说明，不要把 null 当 0。
- YouTube 上传返回 `duplicate:true`：同一频道同一文件已上传过，没有重复上传，直接汇报原 `videoId` 即可；确需重传（如换标题）加 `--force`
  （会新建一条视频，先征得用户同意）。
- YouTube `upload` 返回 `UPLOAD_INTERRUPTED`/`resumable:true`：断点已保存在 `upload-sessions/`，重跑完全相同的命令会续传；
  换文件或换参数不会复用旧会话。返回 `thumbnailSet:false` 时视频已上传成功，只是封面没设上，重跑同命令会补齐封面。
- YouTube `profile` 报 `UNSUPPORTED`（头像/不带 `--locale` 的 `--name`）：官方 API 不支持改频道主名称与头像，请在 YouTube Studio 手动修改；
  `DEFAULT_LANGUAGE_REQUIRED`：频道还没设默认语言，先 `youtube profile --default-language zh-CN --confirm` 再更新本地化。
- YouTube `profile` 更新返回 `verified:false`：修改已提交但复核时未完全生效（可能有延迟），让用户稍后跑 `youtube profile` 查看最新值，不要立即重复提交。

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

- 平台 id 用小写短名（如 `toutiao`、`gzh`、`miniapp`、`baijiahao`、`youtube`），命令固定为
  `kinsliy-cli <平台> <子命令>`；默认只加只读命令，写操作（发布等）仅在用户明确要求时提供，并强制健康检查、只提交一次、不自动重试、发布后核实。
- 统一子命令：`login`、`logout`、`status`、`stats` 必须有；平台特有指标再另加短名
  （如 `works`、`fans`、`income`、`reads`、`uv`、`users`、`health`、`publish-dynamic`、`publish-article`、`upload`、`profile`）。`stats` 返回该平台核心指标全集。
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
