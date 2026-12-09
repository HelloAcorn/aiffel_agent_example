# 뉴스레터 에이전트 — LangGraph 실습 참고 예제

매일 아침 AI 소식 다섯 건을 골라 요약하고, 원문과 대조해 검수한 뒤 디스코드로 보내는 에이전트입니다. 완성도보다 **막히지 않고 끝까지 돌려 보는 것**에 맞춘 가장 단순한 형태입니다. 분기도 병렬도 없이 노드 다섯 개가 한 줄로 이어집니다.

```
START → ① collect → ② select → ③ draft → ④ verify → ⑤ publish → END
         수집         선별         요약         검수          발행
```

## 1. 설치

Python 3.11 이상이 필요합니다. 저장소의 `newsletter` 브랜치를 내려받아 저장소 폴더에서 실행합니다.

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
.venv\Scripts\python tests\test_graph.py     # 키 없이 한 바퀴: "통과" 두 줄이 나오면 준비 끝
```

## 2. 노드 하나씩 실행

`--until`로 원하는 노드에서 멈추고, 노드마다 채운 State 칸을 확인합니다.

```powershell
.venv\Scripts\python -m src.run --until collect   # ① 수집까지 (API 키 없이)
.venv\Scripts\python -m src.run --until select    # ② 선별까지 (.env 에 OPENAI_API_KEY)
.venv\Scripts\python -m src.run --dry-run         # 끝까지, 디스코드로는 보내지 않음
.venv\Scripts\python -m src.run                   # .env 의 DRY_RUN=0 이면 실제 전송
```

```
[① 수집] collect
     articles = 70건
       - (OpenAI) Scaling a coordinated response to critical vulnerabilities
       - (Hugging Face) SPECTER3: Embeddings for scientific search and patent retrieval
       ...
```

막히면 [`docs/00-목차.md`](docs/00-목차.md)에서 해당 단계의 **막혔을 때**를 보세요.

## 구조 둘러보기

- [`docs/00-목차.md`](docs/00-목차.md): 환경 준비부터 노드 하나씩, 디스코드 발행, 매일 자동 실행까지
- `src/graph.py`: State · 노드 다섯 개 · `build()`
- `src/run.py`: 실행하면서 노드마다 바뀐 칸을 출력. `--until`, `--dry-run`
- `tests/test_graph.py`: API 키·인터넷 없이 그래프 한 바퀴 (가짜 LLM)
- `.github/workflows/daily.yml`: 매일 한국 시간 07:30 자동 실행
- [`src/advanced/`](src/advanced/): 같은 에이전트의 확장 구현

직접 추가한 코드와 문서는 MIT 라이선스로 제공합니다.
