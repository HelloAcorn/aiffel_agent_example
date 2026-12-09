"""뉴스레터 에이전트: 수집 → 선별 → 취재 → 검수 → 발행 다섯 노드.

불러오기만 해서는 아무 일도 일어나지 않는다. 실행은 run()을 부를 때만.
"""

from __future__ import annotations

import json
import operator
import os
import re
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Annotated, TypedDict
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import feedparser
import requests
import trafilatura
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from pydantic import BaseModel, Field

# ─────────────────────────── 설정 ───────────────────────────
# 소스는 check_sources.py 의 관문(G1 본문 · G2 최근 게시 · G3 자동 수집 허용)을 통과한 것만 둔다.
# tier 1 = 정보를 직접 발표하는 1차 소스. 선별 경쟁 없이 우선 통과(상한 TIER1_CAP).
SOURCES = [
    {"name": "OpenAI", "url": "https://openai.com/news/rss.xml", "tier": 1},
    {"name": "Google DeepMind", "url": "https://deepmind.google/blog/rss.xml", "tier": 1},
    {"name": "Hugging Face", "url": "https://huggingface.co/blog/feed.xml", "tier": 1},
    {"name": "Google AI", "url": "https://blog.google/technology/ai/rss/", "tier": 1},
    {"name": "TechCrunch", "url": "https://techcrunch.com/category/artificial-intelligence/feed/", "tier": 2},
    {"name": "The Verge", "url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "tier": 2},
    {"name": "MIT Tech Review", "url": "https://www.technologyreview.com/topic/artificial-intelligence/feed", "tier": 2},
    {"name": "Ars Technica", "url": "https://arstechnica.com/ai/feed/", "tier": 2},
    {"name": "AI타임스", "url": "https://www.aitimes.com/rss/allArticle.xml", "tier": 2},
    {"name": "전자신문", "url": "https://rss.etnews.com/Section902.xml", "tier": 2},
    {"name": "Hacker News", "url": "https://hn.algolia.com/api/v1/search_by_date", "tier": 2, "kind": "hn"},
]
# VentureBeat 는 429(자동 요청 거부)라 G3 에서 뺐다.

MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
UA = {"User-Agent": "aiffel-newsletter-agent/0.1"}
TIMEOUT = 15          # 요청 하나가 매달려 전체가 멈추지 않게
PICK_N = 5            # 발행할 최대 건수
TIER1_CAP = 2         # 1차 소스 면제 상한
CHUNK = 40            # 예선 묶음 크기
KEEP = 8              # 묶음마다 예선 통과 건수
SOURCE_CAP = 2        # 한 매체에서 최대 몇 건
MIN_BODY = 600        # G1: 요약 재료로 쓸 본문 최소 길이
READER = "국내 AI 개발팀"


# ─────────────────────────── State ───────────────────────────
class Brief(TypedDict, total=False):
    hours: int                                 # 설정값: 수집 기간
    collected: list[dict]                      # 수집 → 선별 (덮어쓰기)
    picked: list[dict]                         # 선별 → 취재 (덮어쓰기)
    drafted: Annotated[list[dict], operator.add]   # 취재 워커 여러 개가 동시에 씀 → 이어 붙이기
    verified: list[dict]                       # 검수 통과분만 (덮어쓰기: drafted 는 줄일 수 없으므로 칸을 나눔)
    log: Annotated[list[str], operator.add]    # 모든 노드가 한 줄씩


class DraftIn(TypedDict):
    item: dict                                 # 취재 워커는 기사 하나만 받는다


# ─────────────────────────── 구조화된 출력 스키마 ───────────────────────────
class Pick(BaseModel):
    idx: int = Field(description="후보 번호")
    event: str = Field(description="기사가 다루는 사건을 짧게 나타낸 라벨. 같은 사건이면 반드시 같은 라벨")
    reason: str = Field(description="고른 이유 한 줄")


class Shortlist(BaseModel):
    picks: list[Pick] = Field(description="중요한 순서대로")


class Draft(BaseModel):
    headline: str = Field(description="카드 제목. 한국어, 40자 이내")
    summary: str = Field(description="원문 내용만으로 쓴 세 문장 요약. 한국어")
    why: str = Field(description=f"{READER}에게 왜 중요한지 한 문장. 한국어")


class Verdict(BaseModel):
    supported: bool = Field(description="headline 과 summary 의 모든 사실이 원문에서 뒷받침되면 true")
    problems: list[str] = Field(description="원문에 없거나 원문과 다른 내용. 없으면 빈 목록")


# ─────────────────────────── 바깥과 닿는 함수 (테스트에서 바꿔 끼움) ───────────────────────────
_client = None


def llm(schema: type[BaseModel], system: str, user: str) -> BaseModel:
    """구조화된 출력으로 LLM 을 한 번 부른다."""
    global _client
    if _client is None:
        from openai import OpenAI
        _client = OpenAI()
    res = _client.chat.completions.parse(
        model=MODEL,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        response_format=schema,
        temperature=0,
    )
    return res.choices[0].message.parsed


def fetch_feed(src: dict, cutoff: datetime) -> list[dict]:
    """소스 하나에서 수집 기간 안의 글을 공통 형식(title·url·source·at·summary)으로 가져온다."""
    if src.get("kind") == "hn":
        params = {"tags": "story", "query": "AI", "hitsPerPage": 50,
                  "numericFilters": f"created_at_i>{int(cutoff.timestamp())},points>30"}
        hits = requests.get(src["url"], params=params, headers=UA, timeout=TIMEOUT).json()["hits"]
        return [{"title": h["title"], "url": h["url"], "source": src["name"], "tier": src["tier"],
                 "at": h["created_at"], "summary": ""} for h in hits if h.get("url")]

    res = requests.get(src["url"], headers=UA, timeout=TIMEOUT)
    res.raise_for_status()
    out = []
    for e in feedparser.parse(res.content).entries:
        t = e.get("published_parsed") or e.get("updated_parsed")
        at = datetime.fromtimestamp(time.mktime(t), timezone.utc) if t else None
        if not at or at < cutoff:          # 기간 밖이거나 날짜가 없는 글은 버린다
            continue
        out.append({"title": e.get("title", "").strip(), "url": e.get("link", ""), "source": src["name"],
                    "tier": src["tier"], "at": at.isoformat(), "summary": strip_html(e.get("summary", ""))[:500]})
    return out


def fetch_body(url: str) -> str:
    """원문 주소에서 본문을 뽑는다. 실패하면 빈 문자열."""
    try:
        res = requests.get(url, headers=UA, timeout=TIMEOUT)
        res.raise_for_status()
        return trafilatura.extract(res.text) or ""
    except requests.RequestException:
        return ""


def post_webhook(payload: dict) -> int:
    url = os.getenv("DISCORD_WEBHOOK_URL")
    if not url:
        raise RuntimeError("DISCORD_WEBHOOK_URL 이 비어 있습니다. dry-run 으로 돌리거나 값을 넣으세요.")
    return requests.post(url, json=payload, timeout=TIMEOUT).status_code


# ─────────────────────────── 도우미 ───────────────────────────
def strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()


def canon(url: str) -> str:
    """중복 판정용 주소: utm_* 꼬리표와 #조각을 뗀다."""
    p = urlsplit(url)
    q = [(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith("utm_")]
    return urlunsplit((p.scheme, p.netloc.lower(), p.path.rstrip("/"), urlencode(q), ""))


def is_korean(text: str, ratio: float = 0.5) -> bool:
    """한글 한 글자만으로는 한국어라 볼 수 없다: 글자 중 한글 비율로 판정."""
    hangul = len(re.findall(r"[가-힣]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    return hangul > 0 and hangul / (hangul + latin) >= ratio


def listing(items: list[dict]) -> str:
    return "\n".join(f"[{i}] ({it['source']}) {it['title']} — {it['summary'][:160]}" for i, it in enumerate(items))


RANK_SYS = (f"당신은 {READER}을 위한 AI 뉴스 편집자입니다. 후보 기사들을 서로 비교해 독자의 일에 영향이 큰 순서로 고릅니다. "
            "같은 사건을 다룬 기사는 하나만 고르고, 채용 공고·행사 안내·광고성 글은 고르지 않습니다.")


def rank(items: list[dict], k: int) -> list[tuple[dict, Pick]]:
    """후보를 한 화면에 놓고 상대평가로 k건까지 고른다 (Listwise)."""
    if not items:
        return []
    out = llm(Shortlist, RANK_SYS, f"후보 {len(items)}건 중 중요한 순서로 최대 {k}건을 고르세요.\n\n{listing(items)}")
    seen, picked = set(), []
    for p in out.picks:
        if 0 <= p.idx < len(items) and p.idx not in seen:   # 스키마는 형식만 보장: 번호 범위는 코드로 확인
            seen.add(p.idx)
            picked.append((items[p.idx], p))
    return picked[:k]


# ─────────────────────────── 노드 ───────────────────────────
def collect(state: Brief) -> dict:
    """① 수집: 소스를 돌며 기간 안의 글을 모으고 주소로 중복을 지운다. 실패한 소스는 이름을 남긴다."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=state.get("hours", 24))
    seen, items, dead = set(), [], []
    for src in SOURCES:
        try:
            got = fetch_feed(src, cutoff)
        except Exception:                  # 소스 하나가 죽어도 나머지는 계속
            dead.append(src["name"])
            continue
        for it in got:
            key = canon(it["url"])
            if it["url"] and key not in seen:
                seen.add(key)
                items.append(it)
    line = f"① 수집: {len(items)}건 ({len(SOURCES) - len(dead)}/{len(SOURCES)} 소스)"
    if dead:
        line += f" · 실패 소스: {', '.join(dead)}"   # 조용한 실패를 막는 한 줄
    return {"collected": items, "log": [line]}


def select(state: Brief) -> dict:
    """② 선별: 1차 소스 우선 통과(상한) + 2단계 상대평가(예선 → 본선) + 사건·매체 중복을 코드로 거른다."""
    items = state.get("collected", [])
    tier1 = sorted([it for it in items if it["tier"] == 1], key=lambda it: it["at"], reverse=True)
    pinned = [dict(it, event=it["title"], reason="1차 소스 우선 통과") for it in tier1[:TIER1_CAP]]
    rest = [it for it in items if it not in tier1[:TIER1_CAP]]

    # 예선: 묶음끼리는 서로 모른 채 KEEP 건씩. 후보가 적으면 바로 본선.
    if len(rest) > CHUNK:
        finalists = []
        for i in range(0, len(rest), CHUNK):
            try:
                finalists += [it for it, _ in rank(rest[i:i + CHUNK], KEEP)]
            except Exception as e:          # 한 묶음이 실패해도 나머지 묶음은 산다
                print(f"  예선 묶음 {i // CHUNK + 1} 실패: {e}")
    else:
        finalists = rest

    # 본선: 넉넉히 받아 두고, 코드로 사건·매체 중복을 건너뛰며 채운다 (프롬프트는 요청일 뿐)
    need = PICK_N - len(pinned)
    events = Counter(p["event"] for p in pinned)
    per_source = Counter(p["source"] for p in pinned)
    picked, skipped = list(pinned), Counter()
    for it, p in rank(finalists, need + 5) if need > 0 else []:
        if len(picked) >= PICK_N:
            break
        if events[p.event]:
            skipped["같은 사건"] += 1
            continue
        if per_source[it["source"]] >= SOURCE_CAP:
            skipped["매체 상한"] += 1
            continue
        events[p.event] += 1
        per_source[it["source"]] += 1
        picked.append(dict(it, event=p.event, reason=p.reason))

    line = f"② 선별: {len(items)}건 → 예선 {len(finalists)}건 → {len(picked)}건 (1차 소스 면제 {len(pinned)})"
    if skipped:
        line += " · 건너뜀 " + ", ".join(f"{k} {v}" for k, v in skipped.items())
    return {"picked": picked, "log": [line]}


DRAFT_SYS = (f"당신은 {READER}을 위한 AI 뉴스레터 기자입니다. 주어진 원문에 있는 내용만으로 씁니다. "
             "모든 칸은 한국어로 씁니다. 고유명사와 제품명은 원문 표기를 그대로 둬도 됩니다.")


def draft(state: DraftIn) -> dict:
    """③ 취재 워커: 기사 하나의 본문을 가져와 headline·summary·why 로 요약한다. Send 로 기사 수만큼 복제된다."""
    it = state["item"]
    body = fetch_body(it["url"])
    if len(body) < MIN_BODY:                                   # G1: 재료가 없으면 지어내지 않고 빠진다
        return {"drafted": [dict(it, skip="본문 부족")]}
    user = f"제목: {it['title']}\n출처: {it['source']}\n\n원문:\n{body[:12000]}"
    d = llm(Draft, DRAFT_SYS, user)
    if not is_korean(d.headline + d.summary):                  # 지시만으로는 언어가 보장되지 않는다 → 코드로 확인, 한 번 재요청
        d = llm(Draft, DRAFT_SYS + " 이전 답이 영어였습니다. 반드시 한국어 문장으로 다시 쓰세요.", user)
        if not is_korean(d.headline + d.summary):
            return {"drafted": [dict(it, skip="한국어 아님")]}
    return {"drafted": [dict(it, body=body, **d.model_dump())]}


VERIFY_SYS = ("당신은 사실 확인 담당자입니다. 요약이 원문에 근거하는지만 판정합니다. "
              "번역, 단위 환산(three months → 3개월, $60 million → 6000만 달러), 표현 차이는 문제가 아닙니다. "
              "원문에 없는 숫자·이름·주장, 원문과 다른 내용, 과장만 문제로 적습니다.")


def verify(state: Brief) -> dict:
    """④ 검수: 생성과 분리된 호출로 headline·summary 를 원문과 대조한다. why 는 해석이라 대조하지 않는다."""
    drafted = state.get("drafted", [])
    ready = [d for d in drafted if not d.get("skip")]
    skips = Counter(d["skip"] for d in drafted if d.get("skip"))
    verified, fails = [], []
    for d in ready:
        try:
            v = llm(Verdict, VERIFY_SYS, f"원문:\n{d['body'][:12000]}\n\n---\nheadline: {d['headline']}\nsummary: {d['summary']}")
        except Exception as e:
            fails.append(f"{d['title'][:30]}: 검수 호출 실패 {type(e).__name__}")
            continue
        if v.supported:
            verified.append(d)
        else:
            fails.append(f"{d['title'][:30]}: {'; '.join(v.problems)[:120]}")
    lines = [f"③ 취재: {len(state.get('picked', []))}건 → {len(ready)}건"
             + (" · 빠짐 " + ", ".join(f"{k} {v}" for k, v in skips.items()) if skips else ""),
             f"④ 검수: {len(ready)}건 → {len(verified)}건 (verify_fail={len(fails)})"]
    lines += [f"   불합격 - {f}" for f in fails]
    return {"verified": verified, "log": lines}


# Discord embed 한도
MAX_EMBEDS, MAX_TITLE, MAX_DESC, MAX_TOTAL = 10, 256, 4096, 6000
COLOR = 0x4C7C9C


def build_embeds(items: list[dict], today: str) -> dict:
    """발행에 필요한 칸만 골라 embed 로 만든다. 0건이면 '오늘은 조용합니다' (하트비트)."""
    head = {"title": f"AI 브리핑 · {today}", "color": COLOR,
            "description": f"오늘의 핵심 소식 {len(items)}건" if items else "오늘은 조용합니다. 발행 기준을 넘은 소식이 없습니다."}
    embeds = [head]
    for i, it in enumerate(items[:MAX_EMBEDS - 1], start=1):
        desc = f"{it['summary']}\n\n💡 **{it['why']}**"
        embeds.append({"title": f"{i}. {it['headline']}"[:MAX_TITLE], "url": it["url"],
                       "description": desc[:MAX_DESC], "color": COLOR,
                       "footer": {"text": it["source"]}})
    # 합계 6000자를 넘지 않게: 제목·출처·머리말을 뺀 나머지를 카드 본문에 똑같이 나눠 준다
    cards = embeds[1:]
    if cards:
        fixed = sum(len(e["title"]) + len(e.get("description", "")) * (e is head) + len(e.get("footer", {}).get("text", ""))
                    for e in embeds)
        budget = (MAX_TOTAL - fixed) // len(cards)
        for e in cards:
            if len(e["description"]) > budget:
                e["description"] = e["description"][: max(budget - 1, 0)] + "…"
    return {"username": "편집실", "embeds": embeds}


def publish(state: Brief, config: RunnableConfig) -> dict:
    """⑤ 발행: 검수를 통과한 만큼 보낸다. dry_run 은 State 가 아니라 이번 실행의 설정값."""
    dry_run = config.get("configurable", {}).get("dry_run", True)
    items = [{k: it[k] for k in ("headline", "summary", "why", "url", "source")} for it in state.get("verified", [])]
    payload = build_embeds(items, datetime.now().strftime("%Y-%m-%d"))
    if dry_run:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return {"log": [f"⑤ 발행: {len(items)}건 (dry-run, embed {len(payload['embeds'])}개 · 전송 안 함)"]}
    status = post_webhook(payload)
    if status >= 300:
        raise RuntimeError(f"Discord 웹훅 실패: HTTP {status}")   # 실패는 실패로: Actions 가 빨간불을 켠다
    return {"log": [f"⑤ 발행: {len(items)}건 (HTTP {status})"]}


# ─────────────────────────── 그래프 ───────────────────────────
def fan_out(state: Brief):
    """기사 수만큼 취재 워커를 띄운다. 고른 게 없으면 바로 검수(→ 0건 발행 = 하트비트)."""
    picked = state.get("picked", [])
    return [Send("draft", {"item": it}) for it in picked] if picked else "verify"


def build():
    g = StateGraph(Brief)
    for name in ("collect", "select", "draft", "verify", "publish"):
        g.add_node(name, globals()[name])          # 이름으로 찾으니 노드만 다시 정의하면 갈아 끼워진다
    g.add_edge(START, "collect")
    g.add_edge("collect", "select")
    g.add_conditional_edges("select", fan_out, ["draft", "verify"])
    g.add_edge("draft", "verify")
    g.add_edge("verify", "publish")
    g.add_edge("publish", END)
    return g.compile()


def run(hours: int = 24, dry_run: bool | None = None) -> Brief:
    if dry_run is None:
        dry_run = os.getenv("DRY_RUN", "1") != "0"      # 기본값은 '보내지 않음'
    return build().invoke({"hours": hours, "log": []}, {"configurable": {"dry_run": dry_run}})
