"""소스 관문 검사. 소스를 처음 채택할 때나 가끔만 돌린다 (요청이 수십 번, 1~2분 걸림).

    python -m src.advanced.check_sources

G1 본문: 최근 글 3건의 원문에서 뽑은 본문 길이 중앙값이 600자 이상인가 (RSS 요약 길이가 아니라)
G2 생존: 가장 최근 글이 7일 이내인가
G3 허용: 응답이 200이고 robots.txt 가 기사 주소의 자동 수집을 막지 않는가
"""

import statistics
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests

from .graph_full import MIN_BODY, SOURCES, UA, fetch_body, fetch_feed

sys.stdout.reconfigure(encoding="utf-8")


def robots_ok(url: str) -> bool:
    p = urlsplit(url)
    rp = RobotFileParser()
    try:
        res = requests.get(f"{p.scheme}://{p.netloc}/robots.txt", headers=UA, timeout=10)
        if res.status_code >= 400:
            return True                       # robots.txt 가 없으면 막지 않은 것
        rp.parse(res.text.splitlines())
    except requests.RequestException:
        return True
    return rp.can_fetch(UA["User-Agent"], url)


def main() -> None:
    week = datetime.now(timezone.utc) - timedelta(days=7)
    print(f"{'소스':16} {'건수':>4} {'최신':>7} {'본문':>6}  G1 G2 G3")
    for src in SOURCES:
        try:
            items = fetch_feed(src, week)
        except Exception as e:
            print(f"{src['name']:16} 실패 {type(e).__name__}  -  -  ✗")
            continue
        if not items:
            print(f"{src['name']:16} {0:>4} {'7일+':>7} {'-':>6}  -  ✗  -")
            continue
        newest = max(datetime.fromisoformat(it["at"].replace("Z", "+00:00")) for it in items)
        age_h = (datetime.now(timezone.utc) - newest).total_seconds() / 3600
        sample = sorted(items, key=lambda it: it["at"], reverse=True)[:3]
        bodies = [len(fetch_body(it["url"])) for it in sample]
        med = statistics.median(bodies)
        g1, g2, g3 = med >= MIN_BODY, age_h <= 24 * 7, all(robots_ok(it["url"]) for it in sample)
        mark = lambda b: "✓" if b else "✗"  # noqa: E731
        print(f"{src['name']:16} {len(items):>4} {age_h:>6.0f}h {med:>6.0f}  {mark(g1)}  {mark(g2)}  {mark(g3)}")
        time.sleep(0.5)


if __name__ == "__main__":
    main()
