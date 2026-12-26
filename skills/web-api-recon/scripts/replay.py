#!/usr/bin/env python3
"""在当前 task space 的页面上下文里重放一个接口，并按结构摘要打印响应。

用法:
  replay.py --task <空间名> --url <接口URL> [--method GET|POST]
            [--data 'a=1&b=2'] [--json '{"k":1}'] [--save /tmp/recon/out.json]
            [--max-chars 6000]

说明:
  - 用 page.fetch 在页面上下文发起请求（自动带 cookie / 同源语义）。
  - 相对 URL 会按当前页面解析；建议先打开同源的任意后台页面。
  - 只打印结构摘要与截断后的字符串，避免巨量输出；需要原样保留用 --save。
"""
import argparse
import json
import shutil
import subprocess
import sys

JS_TEMPLATE = r'''
const NAME = __NAME__;
const URL = __URL__;
const METHOD = __METHOD__;
const DATA = __DATA__;
const JSONBODY = __JSONBODY__;
const SAVE = __SAVE__;
const MAXCHARS = __MAXCHARS__;

const entry = (await listTaskSpaces()).find((s) => s.name === NAME);
const task = !entry
  ? await createTaskSpace(NAME)
  : entry.ownership === "user"
    ? await claimTaskSpace(NAME)
    : entry.ownership === "agentDelegatedToUser"
      ? await takeOverTaskSpace(NAME)
      : await useTaskSpace(NAME);

const page = task.page("p1");
console.log("page:", await page.url());

const opts = { method: METHOD };
if (JSONBODY) {
  opts.headers = { "content-type": "application/json" };
  opts.body = JSONBODY;
} else if (DATA) {
  opts.headers = { "content-type": "application/x-www-form-urlencoded; charset=UTF-8" };
  opts.body = DATA;
}

const r = await page.fetch(URL, opts);
const body = String(r.body || "");
console.log("status:", r.status, r.statusText || "");
if (SAVE) {
  const fs = await import("node:fs/promises");
  await fs.mkdir(SAVE.replace(/\/[^/]+$/, ""), { recursive: true });
  await fs.writeFile(SAVE, body);
  console.log("saved:", SAVE, "chars:", body.length);
}

const summarize = (j, d = 0) => {
  if (d > 3) return "...";
  if (Array.isArray(j)) return "[arr " + j.length + "] " + JSON.stringify(j.slice(0, 2)).slice(0, 400);
  if (j && typeof j === "object") {
    const o = {};
    for (const [k, v] of Object.entries(j)) {
      if (typeof v === "string" && v.length > 180) o[k] = "<str " + v.length + ">";
      else if (v && typeof v === "object") o[k] = summarize(v, d + 1);
      else o[k] = v;
    }
    return o;
  }
  return j;
};

try {
  const j = JSON.parse(body);
  console.log(JSON.stringify(summarize(j), null, 1).slice(0, MAXCHARS));
} catch (err) {
  console.log("non-json head:", body.slice(0, 1000));
}
'''


def main():
    ap = argparse.ArgumentParser(description="在页面上下文重放接口（ego-browser page.fetch）")
    ap.add_argument("--task", required=True, help="task space 名称")
    ap.add_argument("--url", required=True, help="接口 URL（相对当前页面或完整 URL）")
    ap.add_argument("--method", default="GET", help="HTTP 方法，默认 GET")
    ap.add_argument("--data", default="", help="表单 body（application/x-www-form-urlencoded）")
    ap.add_argument("--json", dest="json_body", default="", help="JSON body 字符串")
    ap.add_argument("--save", default="", help="把原始响应体保存到该路径")
    ap.add_argument("--max-chars", type=int, default=6000, help="摘要最大输出字符数（默认 6000）")
    args = ap.parse_args()

    if not shutil.which("ego-browser"):
        sys.exit("未找到 ego-browser，请先安装 ego lite 或检查 PATH")

    js = (
        JS_TEMPLATE.replace("__NAME__", json.dumps(args.task))
        .replace("__URL__", json.dumps(args.url))
        .replace("__METHOD__", json.dumps(args.method.upper()))
        .replace("__DATA__", json.dumps(args.data))
        .replace("__JSONBODY__", json.dumps(args.json_body))
        .replace("__SAVE__", json.dumps(args.save))
        .replace("__MAXCHARS__", str(args.max_chars))
    )

    p = subprocess.run(["ego-browser", "nodejs"], input=js, text=True)
    sys.exit(p.returncode)


if __name__ == "__main__":
    main()
