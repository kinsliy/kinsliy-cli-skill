# 接口契约模板 & CLI 封装约定

> 勘察结束后按此模板写进项目里的 reference 文档（例如 `docs/api-contract.md`），作为实现依据。
> 契约里**不写真实 token / ticket / cookie**，用 `{token}` 之类的占位符。

## 一、接口清单

| 用途 | 方法 | URL（相对 origin） | 必要参数 | 响应字段路径 | 实测样例值 | 口径/说明 |
| --- | --- | --- | --- | --- | --- | --- |
| 粉丝数 + 昨日新增 | GET | `/misc/useranalysis` | `begin_date`,`end_date`,`source`,`token`,`f=json`,`ajax=1` | `category_list[0].list[]` 取目标日期：`cumulate_user` / `new_user` / `cancel_user` | 2026-12-25：`cumulate_user=2`,`new_user=1` | 累计关注=粉丝数；日期按北京时间 |
| 昨日阅读/分享 | GET | `/misc/appmsganalysis?action=...` | `begin_timestamp`,`end_timestamp`,`token`,`f=json`,`ajax=1` | `...list[]` 中 `scene=9999` 汇总行：`read_uv` / `share_uv` | 2026-12-25：`read_uv=9`,`share_uv=1` | `*_uv` 是人数不是次数 |
| 账号名 | - | 同响应 `user_info.nick_name` | - | `user_info.nick_name` | 某账号 | 只取名字，其余身份字段忽略 |

## 二、请求要点

- **必需 vs 可选**：列出实测删掉仍成功的参数（如 `fingerprint` 可省），实现时**不要带可选参数**。
- **请求方式**：同源 GET/POST 表单；实现中通过浏览器上下文（cookie/UA 与页面一致）或持久化会话发请求。
- **时间口径**：说明业务时区、参数类型（日期串 / 秒级时间戳）、区间端点含义；「昨日」的计算方式写清楚。
- **排序/分页**：数组是否按日期升序，取最后一条还是按日期匹配。
- **失败信号**：
  - 登录失效：302 跳登录页、URL 无 token、HTML 响应
  - 业务失败：`base_resp.ret != 0` 或 `ret != 0`
  - 风控：403 / 429、验证码/滑块/验证页、空数据但 ret=0（需人工确认）

## 三、敏感字段清单（绝不落盘、绝不输出）

| 字段 | 出现位置 | 处理 |
| --- | --- | --- |
| `token` | URL 参数、响应 `base_resp` | 仅用于内存拼接；日志/输出/报错统一替换为 `***` |
| `ticket` / `pass_ticket` / `media_ticket` / `master_ticket` | 响应、cookie | 丢弃 |
| `uin` / `openid` / `wxid` | 响应、页面全局 | 丢弃或仅保存在本地会话文件（0600） |
| `Set-Cookie` / 会话文件内容 | 浏览器、磁盘 | 不输出、不写进业务缓存 |

> 缓存文件只写业务字段（粉丝、阅读、日期、抓取时间）。原始响应只在临时目录做分析，事后删除。

## 四、CLI 封装约定

### 命令与结构
- 一个平台一个一级命令：`<cli> <platform> <sub>`
- 必备子命令：`login` / `logout` / `status` / `stats`（聚合指标）
- 可选：单指标子命令（`fans` / `reads` 等），直接取对应字段
- 帮助：`<cli> help`、`<cli> <platform> --help`、`<cli> <platform> <sub> --help`

### 输出信封（`--json`）
```json
{
  "ok": true,
  "command": "gzh.stats",
  "data": {
    "platform": "gzh",
    "fetchedAt": "2026-12-26T05:00:00.000Z",
    "cached": false,
    "dataDate": "2026-12-25",
    "metrics": { "fans": 2, "reads_yesterday": 9 },
    "account": null
  }
}
```
失败：
```json
{
  "ok": false,
  "command": "gzh.stats",
  "error": { "code": "NEED_LOGIN", "message": "未登录，请运行 ...", "details": {} }
}
```
- `error.code` 建议枚举：`NEED_LOGIN` / `RISK_BLOCKED` / `NOT_FOUND` / `ARG_INVALID` / `INTERNAL`。
- 退出码约定（参考）：0 成功，2 参数错，4 未登录，5 风控/受限，1 其他失败。

### 缓存与节流
- 数据缓存 TTL 默认 **600s**；`--force` 跳过缓存，但**最小刷新间隔 60s**（防循环打爆）。
- 缓存文件写业务字段；原子写（临时文件 + rename）。
- 一次取数只调必要的接口、**串行**执行、接口间留 250–500ms 间隔。

### 会话与凭据
- 会话文件：`<data_home>/profiles/<platform>/session.json`，权限 **0600**，目录 0700。
- `logout` 清会话；`logout --purge-profile` 删整个 profile 目录。
- 登录成功即删除本次二维码截图；不要输出完整登录 URL（含 token）。

### 错误处理
- 遇到风控/验证/`ret != 0` → **立即停止，不重试、不换参数**，报 `RISK_BLOCKED` 并提示用户人工确认。
- 登录失效 → 清本地会话并报 `NEED_LOGIN`，不自动反复登录。
- 响应字段缺失（非 mock 场景）→ 报 `INTERNAL` 或专用码并提示先跑 `status`，不要静默返回 0。

### 浏览器依赖
- 优先使用本机已装 Chrome / Edge（`channel` 或常见安装路径探测）；不默认下载 Chromium。
- 浏览器可执行文件覆盖变量只接受本机绝对路径，不经过 shell 拼接。
