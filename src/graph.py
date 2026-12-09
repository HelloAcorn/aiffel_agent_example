"""뉴스레터 에이전트 (바닐라 버전): 수집 → 선별 → 요약 → 검수 → 발행.

노드 다섯 개가 한 줄로 이어지고, 노드마다 State 칸을 하나씩 채웁니다.
불러오기만 해서는 아무 일도 일어나지 않습니다. 실행은 python src/run.py 로 합니다.
"""

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TypedDict

import feedparser
import requests
import trafilatura
import yaml
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

# ─────────────────────────── 설정 ───────────────────────────
# 누구를 위해, 무엇을 중요하게 고를지는 코드가 아니라 audience.yaml 에 둡니다.
AUDIENCE = yaml.safe_load(Path(__file__).with_name("audience.yaml").read_text(encoding="utf-8"))
READER = AUDIENCE["reader"]
IMPORTANCE = AUDIENCE["importance"]
EXCLUDE = AUDIENCE.get("exclude", [])
PICK_N = AUDIENCE.get("pick_n", 5)   # 하루에 보낼 기사 수

SOURCES = {
    "OpenAI": "https://openai.com/news/rss.xml",
    "Hugging Face": "https://huggingface.co/blog/feed.xml",
    "TechCrunch": "https://techcrunch.com/category/artificial-intelligence/feed/",
    "AI타임스": "https://www.aitimes.com/rss/allArticle.xml",
}
MODEL = os.getenv("OPENAI_MODEL") or "gpt-6.1-terra"
MIN_BODY = 500        # 본문이 이보다 짧으면 요약하지 않는다
HEADERS = {"User-Agent": "aiffel-newsletter-agent/0.1"}
TIMEOUT = 15          # 응답 없는 사이트 하나 때문에 전체가 멈추지 않게


# ─────────────────────────── State ───────────────────────────
class State(TypedDict, total=False):
    hours: int                # 입력: 최근 몇 시간 기사를 모을지
    dry_run: bool             # 입력: 웹후크가 있어도 전송을 건너뛸지
    articles: list[dict]      # ① 수집이 채움
    picked: list[dict]        # ② 선별이 채움
    drafts: list[dict]        # ③ 요약이 채움
    verified: list[dict]      # ④ 검수가 채움
    message: dict             # ⑤ 발행이 채움 (디스코드로 보낸 내용)


# ─────────────────────────── LLM 응답 형식 ───────────────────────────
class Picks(BaseModel):
    numbers: list[int] = Field(description="고른 후보 번호. 중요한 순서대로")


class Draft(BaseModel):
    headline: str = Field(description="한국어 제목, 40자 이내")
    summary: str = Field(description="원문 내용만으로 쓴 한국어 세 문장 요약")
    why: str = Field(description=f"독자({READER})에게 왜 중요한지 한국어 한 문장")


class Verdict(BaseModel):
    ok: bool = Field(description="제목과 요약의 모든 내용이 원문에 있으면 true")
    problem: str = Field(description="원문에 없거나 다른 내용. 없으면 빈 문자열")


# ─────────────────────────── 바깥과 닿는 함수 ───────────────────────────
def ask(schema: type[BaseModel], system: str, user: str) -> BaseModel:
    """LLM 을 한 번 부르고, 답을 schema 모양의 객체로 받는다 (구조화된 출력)."""
    from openai import OpenAI

    res = OpenAI().chat.completions.parse(
        model=MODEL,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        response_format=schema,
    )
    return res.choices[0].message.parsed


def fetch_feed(url: str) -> list:
    """RSS 주소에서 글 목록(entries)을 가져온다."""
    res = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    res.raise_for_status()
    return feedparser.parse(res.content).entries


def fetch_body(url: str) -> str:
    """기사 주소에서 본문 글자만 뽑는다. 실패하면 빈 문자열."""
    try:
        res = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        res.raise_for_status()
        return trafilatura.extract(res.text) or ""
    except requests.RequestException:
        return ""


def strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


# ─────────────────────────── 노드 ───────────────────────────
def collect(state: State) -> dict:
    """① 수집: 소스마다 RSS 를 읽어 최근 글만 모은다."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=state.get("hours", 24))
    articles, seen = [], set()
    for name, url in SOURCES.items():
        try:
            entries = fetch_feed(url)
        except Exception as e:                       # 소스 하나가 죽어도 나머지는 계속
            print(f"  ! 수집 실패: {name} ({type(e).__name__})")
            continue
        for e in entries:
            t = e.get("published_parsed") or e.get("updated_parsed")
            if not t:
                continue
            at = datetime(*t[:6], tzinfo=timezone.utc)
            if at < cutoff or e.link in seen:        # 기간 밖이거나 이미 담은 글
                continue
            seen.add(e.link)
            articles.append({
                "source": name,
                "title": e.title.strip(),
                "url": e.link,
                "summary": strip_html(e.get("summary", ""))[:300],
            })
    return {"articles": articles}


SELECT_PROMPT = (
    "당신은 뉴스 편집자입니다. 후보 기사 목록에서 아래 독자에게 가장 중요한 기사를 고릅니다.\n"
    f"독자: {READER}\n"
    f"중요도 기준: {IMPORTANCE}\n"
    f"고르지 않는 것: {'; '.join(EXCLUDE)}"
)


def select(state: State) -> dict:
    """② 선별: 후보 목록 전체를 LLM 에게 한 번에 보여 주고 PICK_N 건의 번호를 받는다."""
    articles = state.get("articles", [])
    if not articles:
        return {"picked": []}
    listing = "\n".join(f"[{i}] ({a['source']}) {a['title']}" for i, a in enumerate(articles))
    out = ask(Picks, SELECT_PROMPT, f"후보 {len(articles)}건 중 {PICK_N}건을 고르세요.\n\n{listing}")
    numbers = [i for i in dict.fromkeys(out.numbers) if 0 <= i < len(articles)]   # 중복·범위 밖 번호 제거
    return {"picked": [articles[i] for i in numbers[:PICK_N]]}


DRAFT_PROMPT = (
    "당신은 AI 뉴스레터 기자입니다. 주어진 원문에 있는 내용만으로 한국어로 씁니다. "
    "제품명과 고유명사는 원문 표기를 그대로 둬도 됩니다."
)


def draft(state: State) -> dict:
    """③ 요약: 고른 기사마다 본문을 가져와 제목·요약·의미를 쓴다."""
    drafts = []
    for a in state.get("picked", []):
        body = fetch_body(a["url"])
        if len(body) < MIN_BODY:                     # 재료가 없으면 지어내지 않고 건너뛴다
            print(f"  ! 본문이 짧아 건너뜀: {a['title']}")
            continue
        d = ask(Draft, DRAFT_PROMPT, f"제목: {a['title']}\n\n원문:\n{body[:8000]}")
        drafts.append({**a, "body": body, **d.model_dump()})
    return {"drafts": drafts}


VERIFY_PROMPT = (
    "당신은 사실 확인 담당자입니다. 요약이 원문에 근거하는지만 판정합니다. "
    "번역이나 표현 차이는 문제가 아닙니다. 원문에 없는 숫자·이름·주장, 원문과 다른 내용만 문제로 봅니다."
)


def verify(state: State) -> dict:
    """④ 검수: 요약을 쓴 호출과 별개의 호출로, 요약을 원문과 대조한다."""
    verified = []
    for d in state.get("drafts", []):
        v = ask(Verdict, VERIFY_PROMPT, f"원문:\n{d['body'][:8000]}\n\n---\n제목: {d['headline']}\n요약: {d['summary']}")
        if v.ok:
            verified.append(d)
        else:
            print(f"  ! 검수 불합격: {d['headline']} — {v.problem}")
    return {"verified": verified}


def discord_webhook(dry_run: bool = False) -> str:
    return "" if dry_run else os.getenv("DISCORD_WEBHOOK_URL", "").strip()


def publish(state: State) -> dict:
    """⑤ 발행: 웹후크가 있으면 전송하고, 없거나 미리보기 요청이면 출력한다."""
    items = state.get("verified", [])
    today = datetime.now().strftime("%Y-%m-%d")
    embeds = [{
        "title": f"AI 브리핑 · {today}",
        "description": f"오늘의 소식 {len(items)}건" if items else "오늘은 조용합니다. 보낼 소식이 없습니다.",
    }]
    for i, d in enumerate(items, start=1):
        embeds.append({
            "title": f"{i}. {d['headline']}"[:256],
            "url": d["url"],
            "description": f"{d['summary']}\n\n💡 {d['why']}"[:700],
            "footer": {"text": d["source"]},
        })
    message = {"username": "AI 브리핑", "embeds": embeds}

    url = discord_webhook(state.get("dry_run", False))
    if not url:
        print(json.dumps(message, ensure_ascii=False, indent=2))
        return {"message": message}

    try:
        res = requests.post(url, json=message, timeout=TIMEOUT)
        res.raise_for_status()
    except requests.RequestException as e:
        reason = f"HTTP {e.response.status_code}" if e.response is not None else type(e).__name__
        raise RuntimeError(f"디스코드 전송 실패: {reason}") from None
    return {"message": message}


# ─────────────────────────── 그래프 ───────────────────────────
def build():
    g = StateGraph(State)
    g.add_node("collect", collect)
    g.add_node("select", select)
    g.add_node("draft", draft)
    g.add_node("verify", verify)
    g.add_node("publish", publish)
    g.add_edge(START, "collect")
    g.add_edge("collect", "select")
    g.add_edge("select", "draft")
    g.add_edge("draft", "verify")
    g.add_edge("verify", "publish")
    g.add_edge("publish", END)
    return g.compile()
