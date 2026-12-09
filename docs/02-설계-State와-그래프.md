# 02. 설계: State와 그래프

## 할 일

코드를 쓰기 전에 **칸(State)과 상자(노드)**를 먼저 정합니다. 노드는 State를 받아서 **자기가 채울 칸만** 돌려줍니다.

| 노드 | 하는 일 | 읽는 칸 | 채우는 칸 | LLM |
|---|---|---|---|---|
| ① `collect` | RSS 네 곳에서 최근 기사 모으기 | `hours` | `articles` | — |
| ② `select` | 목록을 한 번에 보여 주고 다섯 건 고르기 | `articles` | `picked` | 1번 |
| ③ `draft` | 기사마다 본문을 가져와 제목·요약·의미 쓰기 | `picked` | `drafts` | 기사 수만큼 |
| ④ `verify` | 요약을 원문과 대조해 통과분만 남기기 | `drafts` | `verified` | 기사 수만큼 |
| ⑤ `publish` | 디스코드 메시지 만들어 보내기 | `verified` | `message` | — |

한 번 실행에 LLM 호출은 최대 11번(1 + 5 + 5)입니다.

## 코드

[`src/graph.py`](../src/graph.py)의 State는 칸 이름과 타입뿐입니다.

```python
class State(TypedDict, total=False):
    hours: int                # 입력: 최근 몇 시간 기사를 모을지
    articles: list[dict]      # ① 수집이 채움
    picked: list[dict]        # ② 선별이 채움
    drafts: list[dict]        # ③ 요약이 채움
    verified: list[dict]      # ④ 검수가 채움
    message: dict             # ⑤ 발행이 채움
```

이 예제의 엣지는 분기 없이 한 줄입니다.

```python
def build():
    g = StateGraph(State)
    g.add_node("collect", collect)
    ...
    g.add_edge(START, "collect")
    g.add_edge("collect", "select")
    g.add_edge("select", "draft")
    g.add_edge("draft", "verify")
    g.add_edge("verify", "publish")
    g.add_edge("publish", END)
    return g.compile()
```

LangGraph가 그린 그래프(`build().get_graph().draw_mermaid()`)입니다.

```mermaid
graph TD;
  start([START]) --> collect;
  collect --> select;
  select --> draft;
  draft --> verify;
  verify --> publish;
  publish --> finish([END]);
```

## 바깥과 닿는 함수는 따로 둔다

인터넷이나 LLM을 부르는 일은 노드 안에 직접 쓰지 않고 함수 세 개로 뺐습니다. 테스트는 이 세 개만 가짜로 바꿔 끼웁니다(01장에서 돌린 것).

| 함수 | 하는 일 |
|---|---|
| `fetch_feed(url)` | RSS 글 목록 가져오기 |
| `fetch_body(url)` | 기사 페이지에서 본문만 뽑기 |
| `ask(schema, system, user)` | LLM을 부르고 답을 `schema` 모양으로 받기 |

## 실행해서 확인

[`src/run.py`](../src/run.py)는 그래프를 한 번 돌리면서 **노드가 시작할 때 이름을, 끝날 때 채운 칸을** 찍습니다. `--until`로 원하는 노드에서 멈출 수 있어서, 다음 장부터 노드를 하나씩 확인합니다.

```powershell
.venv\Scripts\python -m src.run --help
```

```
usage: run.py [-h] [--until {collect,select,draft,verify,publish}] [--dry-run]

options:
  -h, --help            show this help message and exit
  --until {collect,select,draft,verify,publish}
                        이 노드까지만 실행
  --dry-run             디스코드로 보내지 않음
```

출력 한 묶음은 이런 모양입니다. 대괄호 줄이 노드 시작, 그 아래가 노드가 채운 칸입니다.

```
[① 수집] collect
     articles = 70건
       - (OpenAI) Scaling a coordinated response to critical vulnerabilities
       ...
```
