"""API 키·네트워크 없이 그래프를 한 바퀴 돌려 보는 테스트.

    python tests/test_graph.py

바깥과 닿는 세 함수(fetch_feed · fetch_body · ask)만 가짜로 바꾸고, 노드와 엣지는 진짜를 씁니다.
"""

import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")
os.environ["DRY_RUN"] = "1"

from src import graph  # noqa: E402
from src.graph import Draft, Picks, Verdict  # noqa: E402

NOW = time.gmtime()
OLD = time.gmtime(time.time() - 7 * 24 * 3600)


def fake_feed(url):
    if "techcrunch" in url:
        raise TimeoutError("응답 없음")                     # 죽은 소스 하나
    host = url.split("/")[2]
    entry = lambda i, t: SimpleNamespace(title=f"{host} 기사 {i}", link=f"https://{host}/{i}",  # noqa: E731
                                         get=lambda k, d=None, t=t: t if k == "published_parsed" else d)
    return [entry(i, NOW) for i in range(3)] + [entry(0, NOW), entry(9, OLD)]   # 중복 1건, 오래된 글 1건


def fake_body(url):
    return "" if url.endswith("/2") else "본문 " * 300      # /2 는 본문 추출 실패


def fake_ask(schema, system, user):
    if schema is Picks:
        return Picks(numbers=[0, 0, 2, 4, 99])               # 중복 번호, 범위 밖 번호 섞기
    if schema is Draft:
        made_up = " 투자액은 50억 달러다." if "huggingface" in user else ""   # 원문에 없는 내용을 일부러 넣음
        return Draft(headline="새 모델 공개", summary="회사가 새 모델을 공개했다." + made_up, why="도입 검토 대상이다.")
    if schema is Verdict:
        return Verdict(ok="50억" not in user, problem="원문에 없는 숫자: 50억 달러")
    raise AssertionError(schema)


graph.fetch_feed, graph.fetch_body, graph.ask = fake_feed, fake_body, fake_ask


def test_full_run():
    out = graph.build().invoke({"hours": 24})
    assert len(out["articles"]) == 9                         # 살아 있는 소스 3곳 × 3건 (중복·오래된 글 제외)
    assert [a["url"] for a in out["picked"]] == [out["articles"][i]["url"] for i in (0, 2, 4)]
    assert all("/2" not in d["url"] for d in out["drafts"])   # 본문 없는 기사는 건너뜀
    assert len(out["drafts"]) == 2 and len(out["verified"]) == 1  # 지어낸 숫자가 든 요약은 검수에서 빠짐
    assert len(out["message"]["embeds"]) == 1 + 1                  # 머리말 + 기사 1건


def test_quiet_day():
    out = graph.publish({"verified": []})
    assert "조용합니다" in out["message"]["embeds"][0]["description"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"통과: {name}")
