# GRE RAG Search Evaluation

[GRE](https://github.com/team-refund/gre-backend)는 해외 구매 분쟁을 해결하기 위해 쇼핑몰의 공식 정책을 검색하고 구매자의 상황에 적용할 수 있는 근거를 분석하는 서비스다. 이 저장소는 GRE의 eBay 정책 RAG 적재·검색 코드를 분리한 후속 성능 검증 프로젝트다.

GRE에서는 검색된 조항의 적용 가능성을 자체 점수로 계산해 청크 크기와 검색 범위에 따른 성능을 비교했다. 그러나 검색되지 않은 필수 정책을 파악하기 어렵고, 조항의 적용 가능성 역시 LLM의 판단에 의존한다. 특히 환불 기한, 비용 부담, 적용 예외처럼 분쟁 판단에 필요한 정책을 놓치면 검색 품질이 높다고 보기 어렵다.

이 프로젝트는 기존 Java 기반 검색 로직을 사용해 검색 설정의 효과를 재현하고, Python RAGAS의 공식 지표로 관련 정책의 검색 순위와 필수 근거 확보 여부를 평가하기 위해 시작했다.

## 실험 구조

```mermaid
flowchart LR
    A[정책 문서] --> B[Spring AI 적재]
    B --> C[pgvector]
    D[에이전트 생성 검색어] --> E[Spring AI 검색]
    C --> E
    E --> F[검색 결과 JSONL]
    F --> G[Python RAGAS]
    H[정답 데이터셋] --> G
    G --> I[설정별 평가 결과]
```

Java는 GRE에서 실제 사용한 HTML 파싱, 토큰 청킹, 임베딩 및 벡터 검색을 실행한다. 검색어는 기존 분쟁 사례 20개를 운영 정책분석 에이전트에 입력하여 생성한 결과로 고정한다. Python은 Java가 반환한 검색 결과와 정책 원문에서 구축한 정답을 결합하여 Context Precision과 Context Recall을 계산한다. 검색 설정을 변경해도 동일한 질문, 정답, 평가 모델로 비교할 수 있다.

| 검색 환경 | 평가 환경 |
| --- | --- |
| Java 21, Spring Boot 4.1.3, Spring AI 2.0.3 | Python 3.12, RAGAS 0.4.4, Pandas 3.1.2 |
| PostgreSQL, pgvector, OpenAI 임베딩 | GPT-6 Luna (`low` reasoning) |

## 실험 설계

청크 크기(450, 300, 200토큰)와 Top-K(15, 10, 5)를 조합하는 3×3 완전 요인 실험을 수행한다. 기존 GRE의 자체 활용 점수 기반 검증을 Context Precision과 Context Recall로 재검증하며, 필수 정책 근거 확보율을 우선 평가한다.

| 청크 크기 | Top-K 15 | Top-K 10 | Top-K 5 |
| --- | --- | --- | --- |
| 450 | E01 | E02 | E03 |
| 300 | E04 | E05 | E06 |
| 200 | E07 | E08 | E09 |

Min Chunk Size 50자, 임베딩 모델 `text-embedding-3-large`(3072차원), 코사인 거리, 유사도 임계값 0.0, 정책 문서 및 검색어 20개를 고정한다. 검색 품질과 본문 토큰 수, 검색 시간을 비교한다. 총 180건의 검색 결과를 평가한다.

## 실행

Java 21, Python 3.12 이상, Docker가 필요하다. `GRE_RAG_DB_PASSWORD`, `OPENAI_API_KEY`를 환경 변수로 설정한다. 설정 예시는 [`.env.example`](.env.example)에 있다.

```bash
python run_experiments.py
```

Python 실행기는 Docker 데이터베이스 시작, 3회 적재, 9개 조건 검색, RAGAS 평가를 차례로 실행한다. 이미 검색이 끝난 실험은 `python run_experiments.py --evaluate-run factorial_YYYYMMDD_HHMMSS`로 평가를 재개할 수 있다.

정책 원문 기반 LLM 정답은 Q01~Q20 모두 작성했다. 인용 근거 257개는 공백 정규화 후 정책 원문과 일치함을 확인했다. 9개 검색 조건에 대해 RAGAS 점수 180건을 측정했다. Context Recall은 E01(450토큰, Top-K 15)에서 0.5529로 가장 높았고, Context Precision은 E06(300토큰, Top-K 5)에서 0.8015로 가장 높았다. 전체 결과는 [실험 비교표](evaluation/experiment_comparison.csv)에서 확인할 수 있다. 평가 데이터셋 및 모델 판단의 사람 검토는 추가로 필요하다. `--plan-only` 옵션으로 API 호출 없이 9개 조건을 확인할 수 있다.

세부 평가 방법과 Python 직접 실행 방법은 [evaluation/README.md](evaluation/README.md)를 참고한다.
