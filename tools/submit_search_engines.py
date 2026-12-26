#!/usr/bin/env python3
"""把 sitemap.xml 里的页面提交给搜索引擎，加快收录。

用法（在仓库根目录执行）：
    python tools/submit_search_engines.py
    python tools/submit_search_engines.py --baidu TOKEN
    python tools/submit_search_engines.py --bing-key BING_API_KEY

环境变量 BING_API_KEY / BAIDU_TOKEN 也可以替代对应参数。

IndexNow：Bing / Yandex / Naver / Seznam 共用，提交后通常几分钟内开始抓取。
Bing Webmaster API：需要 Bing Webmaster Tools → Settings → API access 里生成 key。
百度：需要在百度搜索资源平台「普通收录 → API 提交」拿到 token。
Google 没有即时提交接口，只能在 Search Console 里逐条「请求编入索引」。
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITEMAP = ROOT / "sitemap.xml"
HOST = "www.macromolecules.net.cn"
KEY = "4e4207d83f9b4c27affe674b2a52394d"
KEY_LOCATION = f"https://{HOST}/{KEY}.txt"
INDEXNOW_ENDPOINT = "https://api.indexnow.org/indexnow"
BAIDU_ENDPOINT = "http://data.zz.baidu.com/urls"
SITE = f"https://{HOST}"


def load_urls():
    tree = ET.parse(SITEMAP)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = []
    for node in tree.getroot().findall("s:url", ns):
        loc = node.findtext("s:loc", namespaces=ns)
        if loc:
            urls.append(loc.strip())
    return urls


def post(url, body, content_type):
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": content_type, "User-Agent": f"{HOST}-submitter/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")


def submit_indexnow(urls):
    payload = {
        "host": HOST,
        "key": KEY,
        "keyLocation": KEY_LOCATION,
        "urlList": urls,
    }
    status, text = post(
        INDEXNOW_ENDPOINT,
        json.dumps(payload).encode("utf-8"),
        "application/json; charset=utf-8",
    )
    print(f"[IndexNow] HTTP {status} {text.strip() or '(no body)'}")


def submit_baidu(urls, token):
    # 百度这个接口要求 site 原样传 https://...，不能做 URL 编码，
    # 否则会返回 400 {"error":400,"message":"site init fail"}。
    endpoint = f"{BAIDU_ENDPOINT}?site={SITE}&token={urllib.parse.quote(token, safe='')}"
    status, text = post(
        endpoint,
        "\n".join(urls).encode("utf-8"),
        "text/plain",
    )
    print(f"[Baidu] HTTP {status} {text.strip() or '(no body)'}")


def submit_bing(urls, api_key):
    """Bing Webmaster Tools 的 URL 提交 API（每次一个 URL）。"""
    query = urllib.parse.urlencode({"apikey": api_key})
    endpoint = f"https://ssl.bing.com/webmaster/api.svc/json/SubmitUrl?{query}"
    ok = 0
    errors = []
    for url in urls:
        body = json.dumps({"siteUrl": SITE, "url": url}).encode("utf-8")
        status, text = post(endpoint, body, "application/json; charset=utf-8")
        if status in (200, 201, 202):
            ok += 1
        else:
            errors.append(f"{url} -> HTTP {status} {text.strip()[:120]}")
    print(f"[Bing API] 成功 {ok}/{len(urls)}")
    for err in errors:
        print("  " + err)


def main():
    parser = argparse.ArgumentParser(description="提交站点 URL 到搜索引擎")
    parser.add_argument("--baidu", help="百度搜索资源平台普通收录 API 的 token")
    parser.add_argument("--bing-key", help="Bing Webmaster Tools 的 API key")
    args = parser.parse_args()

    bing_key = args.bing_key or os.environ.get("BING_API_KEY", "").strip()
    baidu_token = args.baidu or os.environ.get("BAIDU_TOKEN", "").strip()

    urls = load_urls()
    print(f"读取到 {len(urls)} 个 URL：")
    for u in urls:
        print("  " + u)

    submit_indexnow(urls)
    if bing_key:
        submit_bing(urls, bing_key)
    else:
        print("[Bing API] 未提供 --bing-key / BING_API_KEY，已跳过（IndexNow 已提交）")
    if baidu_token:
        submit_baidu(urls, baidu_token)
    else:
        print("[Baidu] 未提供 --baidu / BAIDU_TOKEN，已跳过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
