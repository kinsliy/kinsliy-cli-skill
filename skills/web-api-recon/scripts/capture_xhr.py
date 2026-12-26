#!/usr/bin/env python3
"""在 ego-browser 中打开页面，抓取 XHR/Fetch 接口响应，保存到 /tmp/recon/。

用法:
  capture_xhr.py --task <空间名> --url <页面URL> [--match <URL正则>] [--settle-ms 5000] [--out /tmp/recon]

说明:
  - 复用同一个 task space（已存在则复用；已结束/归用户则接管）。
  - 只打印并保存 XHR/Fetch（或 JSON mime）响应，过滤静态资源与 oss 图片。
  - 响应体原样存盘（可能含敏感字段），分析完请清理 /tmp/recon/。
"""
import argparse
import json
import shutil
import subprocess
import sys

JS_TEMPLATE = r'''
const NAME = __NAME__;
const URL = __URL__;
const MATCH = __MATCH__;
const SETTLE = __SETTLE__;
const OUT = __OUT__;

const fs = await import("node:fs/promises");

const entry = (await listTaskSpaces()).find((s) => s.name === NAME);
const task = !entry
  ? await createTaskSpace(NAME)
  : entry.ownership === "user"
    ? await claimTaskSpace(NAME)
    : entry.ownership === "agentDelegatedToUser"
      ? await takeOverTaskSpace(NAME)
      : await useTaskSpace(NAME);

const page = task.page("p1");
await page.cdp("Network.enable");
await page.events();
if (URL) await page.goto(URL);
await page.waitForTimeout(SETTLE);
const evs = await page.events();

const sent = new Map();
for (const e of evs) {
  if (e.method === "Network.requestWillBeSent") sent.set(e.params.requestId, e.params.request);
}

const re = MATCH ? new RegExp(MATCH, "i") : null;
const hits = [];
for (const e of evs) {
  if (e.method !== "Network.responseReceived") continue;
  const r = e.params.response;
  const u = r.url || "";
  const mime = r.mimeType || "";
  const isXhr = e.params.type === "XHR" || e.params.type === "Fetch" || /json/i.test(mime);
  if (!isXhr) continue;
  if (/\.(js|css|png|jpe?g|gif|svg|woff2?|ico|map)(\?|$)/i.test(u)) continue;
  if (re && !re.test(u)) continue;
  hits.push({ e, r, u });
}

console.log("page:", await page.url());
console.log("title:", await page.title());
console.log("matches:", hits.length);

await fs.mkdir(OUT, { recursive: true });
let i = 0;
for (const { e, r, u } of hits) {
  i++;
  const req = sent.get(e.params.requestId);
  console.log("\n=== [" + i + "] HTTP " + r.status + " " + ((req && req.method) || "GET") + " " + u);
  if (req && req.postData) console.log("POSTDATA:", req.postData.slice(0, 800));
  let body = "";
  try {
    const b = await page.cdp("Network.getResponseBody", { requestId: e.params.requestId });
    body = b.base64Encoded ? Buffer.from(b.body, "base64").toString("utf8") : String(b.body);
  } catch (err) {
    console.log("body err:", String(err));
    continue;
  }
  const file = OUT + "/resp-" + i + ".txt";
  await fs.writeFile(file, body);
  console.log("saved:", file, "chars:", body.length);
  console.log("head:", body.slice(0, 1200));
}
'''


def main():
    ap = argparse.ArgumentParser(description="抓取页面 XHR/Fetch 接口响应（ego-browser）")
    ap.add_argument("--task", required=True, help="task space 名称（唯一标识，后面可复用）")
    ap.add_argument("--url", default="", help="要打开的页面 URL；留空表示复用当前页面")
    ap.add_argument("--match", default="", help="只保留 URL 匹配该正则的接口")
    ap.add_argument("--settle-ms", type=int, default=5000, help="等待 XHR 落地的时间毫秒（默认 5000）")
    ap.add_argument("--out", default="/tmp/recon", help="响应体保存目录（默认 /tmp/recon）")
    args = ap.parse_args()

    if not shutil.which("ego-browser"):
        sys.exit("未找到 ego-browser，请先安装 ego lite 或检查 PATH")

    js = (
        JS_TEMPLATE.replace("__NAME__", json.dumps(args.task))
        .replace("__URL__", json.dumps(args.url))
        .replace("__MATCH__", json.dumps(args.match))
        .replace("__SETTLE__", str(args.settle_ms))
        .replace("__OUT__", json.dumps(args.out))
    )

    p = subprocess.run(["ego-browser", "nodejs"], input=js, text=True)
    sys.exit(p.returncode)


if __name__ == "__main__":
    main()
