# GRE RAG Search Evaluation

[GRE](https://github.com/team-refund/gre-backend)는 해외 구매 분쟁을 해결하기 위해 쇼핑몰의 공식 정책을 검색하고 구매자의 상황에 적용할 수 있는 근거를 분석하는 서비스다. 이 저장소는 GRE의 eBay 정책 RAG 적재·검색 코드를 분리한 후속 성능 검증 프로젝트다.

GRE에서는 검색된 조항의 적용 가능성을 자체 점수로 계산해 청크 크기와 검색 범위에 따른 성능을 비교했다. 그러나 검색되지 않은 필수 정책을 파악하기 어렵고, 조항의 적용 가능성 역시 LLM의 판단에 의존한다. 특히 환불 기한, 비용 부담, 적용 예외처럼 분쟁 판단에 필요한 정책을 놓치면 검색 품질이 높다고 보기 어렵다.

이 프로젝트는 기존 Java 기반 검색 로직을 사용해 검색 설정의 효과를 재현하고, Python RAGAS의 공식 지표로 관련 정책의 검색 순위와 필수 근거 확보 여부를 평가하기 위해 시작했다.

## 실험 구조

```mermaid
flowchart LR
    A[정책 문서] --> B[Spring AI 적재]
    B --> C[pgvector]
    D[테스트 검색어] --> E[Spring AI 검색]
    C --> E
    E --> F[검색 결과 JSONL]
    F --> G[Python RAGAS]
    H[정답 데이터셋] --> G
    G --> I[설정별 평가 결과]
```

Java는 GRE에서 실제 사용한 HTML 파싱, 토큰 청킹, 임베딩 및 벡터 검색을 실행한다. Python은 Java가 반환한 검색 결과와 정책 원문에서 구축한 정답을 결합하여 Context Precision과 Context Recall을 계산한다. 검색 설정을 변경해도 동일한 질문, 정답, 평가 모델로 비교할 수 있다.

| 검색 환경 | 평가 환경 |
| --- | --- |
| Java 21, Spring Boot 4.1.3, Spring AI 2.0.3 | Python 3.12, RAGAS 0.4.4, Pandas 3.1.2 |
| PostgreSQL, pgvector, OpenAI 임베딩 | GPT-6.2 Sol (`medium` reasoning) |

## 실행

Java 21과 Docker가 필요하다. `GRE_RAG_DB_PASSWORD`, `OPENAI_API_KEY`를 환경 변수로 설정한다. 설정 예시는 [`.env.example`](.env.example)에 있다.

```powershell
# 데이터베이스와 Java 검색 환경 실행
docker compose up -d --wait
.\gradlew.bat bootRun --args='--gre.rag.command=ingest'
.\gradlew.bat bootRun --args='--gre.rag.command=search --gre.rag.condition=baseline'

# RAGAS 평가
docker build -t gre-rag-evaluation evaluation
docker run --rm -e OPENAI_API_KEY -v "${PWD}:/workspace" gre-rag-evaluation results/baseline.jsonl --output-dir evaluation/results/baseline
```

평가에 앞서 `evaluation/data/evaluation_questions.jsonl`의 정답과 근거를 완성한다. 현재 20문항 중 첫 문항에 정답 작성 예시가 있으며, 실제 RAGAS 점수는 측정 전이다. 청킹 설정, Top-K, 검색어 언어를 변경해 실험을 반복하면 문항별 평가 점수와 설정별 비교 CSV를 얻을 수 있다.

세부 평가 방법과 Python 직접 실행 방법은 [evaluation/README.md](evaluation/README.md)를 참고한다.
