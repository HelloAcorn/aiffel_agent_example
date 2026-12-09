"""뉴스레터 에이전트를 한 번 실행하고, 노드마다 바뀐 State 칸을 출력합니다.

    python -m src.run                    # 끝까지 실행 (DRY_RUN=1 이면 디스코드로 보내지 않음)
    python -m src.run --until collect    # ① 수집까지만 (API 키 없이 가능)
    python -m src.run --until select     # ② 선별까지만
    python -m src.run --dry-run          # .env 와 상관없이 보내지 않음
"""

import argparse
import os
import sys

from dotenv import load_dotenv

load_dotenv()
sys.stdout.reconfigure(encoding="utf-8")

from .graph import build  # noqa: E402

STEPS = ["collect", "select", "draft", "verify", "publish"]
NAMES = {"collect": "① 수집", "select": "② 선별", "draft": "③ 요약", "verify": "④ 검수", "publish": "⑤ 발행"}


def show(node: str, changed: dict) -> None:
    """노드가 돌려준 칸을 사람이 읽기 좋게 찍는다."""
    for key, value in changed.items():
        if key == "message":
            sent = "보내지 않음 (dry-run)" if os.getenv("DRY_RUN", "1") != "0" else "디스코드로 보냄"
            print(f"     {key} = embed {len(value['embeds'])}개 · {sent}")
            continue
        print(f"     {key} = {len(value)}건")
        for item in value[:10]:
            print(f"       - ({item['source']}) {item.get('headline') or item['title']}")
        if len(value) > 10:
            print(f"       … 외 {len(value) - 10}건")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--until", choices=STEPS, default="publish", help="이 노드까지만 실행")
    parser.add_argument("--dry-run", action="store_true", help="디스코드로 보내지 않음")
    args = parser.parse_args()
    if args.dry_run:
        os.environ["DRY_RUN"] = "1"

    hours = int(os.getenv("HOURS", "24"))
    print(f"최근 {hours}시간 기사로 브리핑을 만듭니다.\n")
    # stream_mode="tasks": 노드가 시작할 때 한 번, 끝날 때 한 번(result 포함) 알려 준다
    for event in build().stream({"hours": hours}, stream_mode="tasks"):
        node = event["name"]
        if "result" not in event:                      # 시작
            print(f"[{NAMES[node]}] {node}")
            continue
        if event.get("error"):                         # 노드 안에서 오류: 숨기지 않고 멈춘다
            raise event["error"]
        show(node, dict(event["result"] or {}))        # 끝: 노드가 돌려준 칸
        print()
        if node == args.until and node != "publish":
            print(f"--until {node}: 여기서 멈춥니다.")
            return


if __name__ == "__main__":
    main()
