"""네트워크·API 키 없이 그래프 전체를 한 바퀴 돌려 보는 테스트.

    python tests/test_graph_full.py

바깥과 닿는 함수(fetch_feed · fetch_body · llm · post_webhook)만 가짜로 바꾸고, 노드와 엣지는 진짜를 쓴다.
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from src.advanced import graph_full as graph  # noqa: E402
from src.advanced.graph_full import Draft, Pick, Shortlist, Verdict  # noqa: E402

NOW = datetime.now(timezone.utc).isoformat()


def fake_feed(src, cutoff):
    if src["name"] == "The Verge":
        raise TimeoutError("응답 없음")                       # 죽은 소스 하나
    n = 2 if src["tier"] == 1 else 8
    return [{"title": f"{src['name']} 기사 {i}", "url": f"https://{src['name'].replace(' ', '')}.test/{i}?utm_source=rss",
             "source": src["name"], "tier": src["tier"], "at": NOW, "summary": "요약"} for i in range(n)] + \
           [{"title": "중복", "url": f"https://{src['name'].replace(' ', '')}.test/0", "source": src["name"],
             "tier": src["tier"], "at": NOW, "summary": ""}]   # utm 만 다른 같은 글 → 지워져야 함


def fake_body(url):
    return "" if url.endswith("/3") else "본문 " * 400            # /3 은 본문 추출 실패


CALLS = {"draft": 0}


def fake_llm(schema, system, user):
    if schema is Shortlist:
        n = user.count("\n[") + 1
        # 앞의 두 후보는 같은 사건 → 코드가 하나를 건너뛰어야 함
        return Shortlist(picks=[Pick(idx=i, event="같은 사건" if i < 2 else f"사건{i}", reason="중요")
                                for i in range(min(n, 13))] + [Pick(idx=999, event="x", reason="범위 밖")])
    if schema is Draft:
        CALLS["draft"] += 1
        if "기사 5" in user and "다시 쓰세요" not in system:
            return Draft(headline="English headline", summary="This is English.", why="Important.")
        return Draft(headline="새 모델 공개", summary="회사가 새 모델을 공개했다. 성능이 올랐다. 가격은 그대로다.", why="도입 검토 대상이다.")
    if schema is Verdict:
        bad = "환각" in user
        return Verdict(supported=not bad, problems=["원문에 없는 숫자"] if bad else [])
    raise AssertionError(schema)


graph.fetch_feed, graph.fetch_body, graph.llm = fake_feed, fake_body, fake_llm
graph.post_webhook = lambda payload: 204


def test_full_run():
    out = graph.run(hours=24, dry_run=True)
    log = "\n".join(out["log"])
    print(log)
    assert "실패 소스: The Verge" in log                      # 조용한 실패 방지
    assert all("중복" != it["title"] for it in out["collected"])   # utm 만 다른 주소는 한 건
    assert len(out["picked"]) <= graph.PICK_N
    events = [p["event"] for p in out["picked"]]
    assert len(events) == len(set(events))                     # 같은 사건은 한 건만
    assert max(__import__("collections").Counter(p["source"] for p in out["picked"]).values()) <= graph.SOURCE_CAP
    assert sum(p["tier"] == 1 for p in out["picked"]) >= 1     # 1차 소스 면제
    assert len(out["drafted"]) == len(out["picked"])          # 워커 결과가 리듀서로 모두 합쳐짐
    assert all(set(v) >= {"headline", "summary", "why"} for v in out["verified"])
    assert [l[0] for l in out["log"][:5]] == ["①", "②", "③", "④", "⑤"]


def test_verify_catches_planted_error():
    """일부러 틀린 요약을 넣었을 때 검수가 걸러야 한다 (verify_fail 이 늘 0이면 의심)."""
    d = {"title": "t", "body": "본문", "headline": "h", "summary": "환각: 50억 달러", "why": "w", "url": "u", "source": "s"}
    out = graph.verify({"picked": [d], "drafted": [d]})
    assert out["verified"] == [] and "verify_fail=1" in out["log"][1]


def test_draft_worker_paths():
    base = {"title": "t", "source": "s", "tier": 2, "at": NOW, "summary": ""}
    assert graph.draft({"item": dict(base, url="https://x.test/3")})["drafted"][0]["skip"] == "본문 부족"
    before = CALLS["draft"]
    out = graph.draft({"item": dict(base, title="기사 5", url="https://x.test/5")})["drafted"][0]
    assert CALLS["draft"] - before == 2 and out["headline"] == "새 모델 공개"   # 영어 → 한 번 재요청 후 한국어


def test_quiet_day_heartbeat():
    p = graph.build_embeds([], "2026-12-09")
    assert len(p["embeds"]) == 1 and "조용" in p["embeds"][0]["description"]


def test_embed_limits():
    items = [{"headline": "가" * 300, "summary": "나" * 3000, "why": "다", "url": "u", "source": "s"} for _ in range(12)]
    p = graph.build_embeds(items, "2026-12-09")
    assert len(p["embeds"]) <= graph.MAX_EMBEDS
    assert all(len(e["title"]) <= graph.MAX_TITLE for e in p["embeds"])
    total = sum(len(e.get("title", "")) + len(e.get("description", "")) + len(e.get("footer", {}).get("text", "")) for e in p["embeds"])
    assert total <= graph.MAX_TOTAL


def test_korean_check():
    assert graph.is_korean("오픈AI가 새 모델을 공개했다")
    assert not graph.is_korean("OpenAI released 새 model today")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"통과: {name}")
