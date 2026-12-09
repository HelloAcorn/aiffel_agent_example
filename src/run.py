"""뉴스레터 에이전트를 한 번 실행하고, 노드마다 바뀐 State 칸을 출력합니다.

    python src/run.py                    # 끝까지 실행 (웹후크가 있으면 디스코드 전송)
    python src/run.py --until collect    # ① 수집까지만 (API 키 없이 가능)
    python src/run.py --until select     # ② 선별까지만
    python src/run.py --dry-run          # .env 와 상관없이 보내지 않음

실행이 끝나면(중간에 멈추거나 실패해도) src/store/metrics.jsonl 에 한 줄을 남깁니다.
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
sys.stdout.reconfigure(encoding="utf-8")

from graph import build, discord_webhook  # noqa: E402

STEPS = ["collect", "select", "draft", "verify", "publish"]
NAMES = {"collect": "① 수집", "select": "② 선별", "draft": "③ 요약", "verify": "④ 검수", "publish": "⑤ 발행"}
METRICS = Path(__file__).with_name("store") / "metrics.jsonl"


def show(changed: dict, dry_run: bool) -> None:
    """노드가 돌려준 칸을 사람이 읽기 좋게 찍는다."""
    for key, value in changed.items():
        if key == "message":
            sent = "보내지 않음 (dry-run)" if dry_run else "디스코드로 보냄"
            print(f"     {key} = embed {len(value['embeds'])}개 · {sent}")
            continue
        print(f"     {key} = {len(value)}건")
        for item in value[:10]:
            print(f"       - ({item['source']}) {item.get('headline') or item['title']}")
        if len(value) > 10:
            print(f"       … 외 {len(value) - 10}건")


def record(changed: dict, rec: dict) -> None:
    """노드가 채운 칸에서 건수와 제목만 실행 기록에 옮긴다."""
    for key, value in changed.items():
        if key == "message":
            rec["embeds"] = len(value["embeds"])
            continue
        rec["counts"][key] = len(value)
        if key in ("picked", "verified"):
            rec[key] = [f"({it['source']}) {it.get('headline') or it['title']}" for it in value]


def save(rec: dict) -> None:
    METRICS.parent.mkdir(exist_ok=True)
    with METRICS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--until", choices=STEPS, default="publish", help="이 노드까지만 실행")
    parser.add_argument("--dry-run", action="store_true", help="디스코드로 보내지 않음")
    args = parser.parse_args()
    dry_run = not discord_webhook(args.dry_run)
    hours = int(os.getenv("HOURS", "24"))
    rec = {"at": datetime.now().isoformat(timespec="seconds"), "hours": hours, "until": args.until,
           "dry_run": dry_run, "counts": {}}
    print(f"최근 {hours}시간 기사로 브리핑을 만듭니다.\n")
    try:
        # stream_mode="tasks": 노드가 시작할 때 한 번, 끝날 때 한 번(result 포함) 알려 준다
        for event in build().stream({"hours": hours, "dry_run": dry_run}, stream_mode="tasks"):
            node = event["name"]
            if "result" not in event:                      # 시작
                print(f"[{NAMES[node]}] {node}")
                continue
            if event.get("error"):                         # 노드 안에서 오류: 숨기지 않고 멈춘다
                raise event["error"]
            changed = dict(event["result"] or {})
            show(changed, dry_run)                         # 끝: 노드가 돌려준 칸
            record(changed, rec)
            print()
            if node == args.until and node != "publish":
                print(f"--until {node}: 여기서 멈춥니다.")
                return
    except Exception as e:
        rec["error"] = f"{type(e).__name__}: {e}"[:300]   # 실패한 실행도 기록에 남긴다
        raise
    finally:
        save(rec)


if __name__ == "__main__":
    main()
