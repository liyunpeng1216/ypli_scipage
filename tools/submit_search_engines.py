#!/usr/bin/env python3
"""把 sitemap.xml 里的页面提交给搜索引擎，加快收录。

用法（在仓库根目录执行）：
    python tools/submit_search_engines.py
    python tools/submit_search_engines.py --baidu TOKEN

IndexNow：Bing / Yandex / Naver / Seznam 共用，提交后通常几分钟内开始抓取。
百度：需要在百度搜索资源平台「普通收录 → API 提交」拿到 token，通过 --baidu 传入。
Google 没有即时提交接口，只能在 Search Console 里逐条「请求编入索引」。
"""
import argparse
import json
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
    query = urllib.parse.urlencode({"site": SITE, "token": token})
    status, text = post(
        f"{BAIDU_ENDPOINT}?{query}",
        "\n".join(urls).encode("utf-8"),
        "text/plain",
    )
    print(f"[Baidu] HTTP {status} {text.strip() or '(no body)'}")


def main():
    parser = argparse.ArgumentParser(description="提交站点 URL 到搜索引擎")
    parser.add_argument("--baidu", help="百度搜索资源平台普通收录 API 的 token")
    args = parser.parse_args()

    urls = load_urls()
    print(f"读取到 {len(urls)} 个 URL：")
    for u in urls:
        print("  " + u)

    submit_indexnow(urls)
    if args.baidu:
        submit_baidu(urls, args.baidu)
    else:
        print("[Baidu] 未提供 --baidu TOKEN，已跳过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
