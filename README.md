# 뉴스레터 에이전트 — LangGraph 실습 참고 예제

매일 아침 AI 소식 다섯 건을 골라 요약하고, 원문과 대조해 검수한 뒤 디스코드로 보내는 에이전트입니다. 완성도보다 **막히지 않고 끝까지 돌려 보는 것**에 맞춘 가장 단순한 형태입니다. 분기도 병렬도 없이 노드 다섯 개가 한 줄로 이어집니다.

```
START → ① collect → ② select → ③ draft → ④ verify → ⑤ publish → END
         수집         선별         요약         검수          발행
```

**실습 프로젝트 「나만의 뉴스레터 에이전트 구축하기」**의 코드와 보고서는 `src/`에, 실습 문서는 `docs/`에, 예약 실행 설정은 `.github/`에 있습니다. 의존성 목록은 저장소 루트에 둡니다.

```
newsletter/
├── src/
│   ├── graph.py            # LangGraph 워크플로우 (State · 노드 다섯 개 · build())
│   ├── run.py              # 실행 스크립트 (--until, --dry-run)
│   ├── audience.yaml       # 타깃 독자, 중요도 기준, 제외 조건, 보낼 건수
│   ├── store/metrics.jsonl # 실행·검수 기록 (실행마다 한 줄 추가)
│   └── REPORT.md           # 결과 보고서 양식
├── .env.example            # .env 로 복사해서 키를 채움
├── requirements.txt        # 의존성 패키지 목록
├── docs/                   # 장별 따라하기 + 과제로 가져갈 때 볼 것
└── .github/workflows/daily.yml   # 매일 한국 시간 07:30 자동 실행
```

## 1. 설치

Python 3.11 이상이 필요합니다. 저장소의 `newsletter` 브랜치를 내려받아 저장소 폴더에서 실행합니다.

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
.venv\Scripts\python src/run.py --help      # API 키 없이 설치 확인
```

## 2. 노드 하나씩 실행

`--until`로 원하는 노드에서 멈추고, 노드마다 채운 State 칸을 확인합니다.

```powershell
.venv\Scripts\python src/run.py --until collect   # ① 수집까지 (API 키 없이)
.venv\Scripts\python src/run.py --until select    # ② 선별까지 (.env 에 OPENAI_API_KEY)
.venv\Scripts\python src/run.py                   # 웹후크 URL이 있으면 전송, 없으면 출력만
```


막히면 [실습 목차](docs/목차.md)에서 해당 단계의 **막혔을 때**를 보세요.

## 3. 내 과제로 가져가기

이 예제는 **참고용**입니 여러분들의 창의력과 개발 실력을 맘껏 뽐내주세요!

