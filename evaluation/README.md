# GRE RAGAS 검색 품질 평가

[RAG 평가 강의자료](https://drive.google.com/drive/folders/10BA3LnIePXczpFGj8Nstj6NAiiDxr-7K)의 질문 데이터셋, 검색 결과 결합, 문항별 RAGAS 점수와 진단, 설정별 비교 흐름을 적용한다. Java의 `results/<condition>.jsonl`을 재사용한다.

## 환경

Python 3.12 권장. RAGAS 0.4.4의 공식 collections 평가 API와 `llm_factory()`를 사용한다. 평가 모델은 `gpt-6.2-sol`, reasoning effort는 `medium`이다. 모든 조건에 동일한 모델을 사용한다.

```powershell
cd C:\project\gre-rag-search
python -m venv evaluation/.venv
.\evaluation\.venv\Scripts\python.exe -m pip install -r evaluation/requirements.txt
```

OpenAI API 키는 `OPENAI_API_KEY` 환경 변수로 전달한다. 라이브러리 버전 호환성과 모델 접근 권한은 설치 및 실제 평가 시 확인한다.

호스트에 Python이 설치되어 있지 않다면 Docker로 평가 환경을 실행할 수 있다. 아래 명령은 프로젝트 루트에서 실행하며, `docker run -e OPENAI_API_KEY`는 현재 환경 변수의 키를 전달한다.

```powershell
docker build -t gre-rag-evaluation evaluation
docker run --rm -e OPENAI_API_KEY -v "${PWD}:/workspace" gre-rag-evaluation results/baseline.jsonl --output-dir evaluation/results/baseline
```

## 정답 데이터셋

`data/evaluation_questions.jsonl`은 Java의 한국어·영어 질의 20개를 연결한 초기 편집용 데이터셋이다. Q01은 저장된 정책 본문을 기준으로 정답과 근거를 작성한 예시다. Q02~Q20의 `reference`, `reference_contexts`, `reference_sources`를 정책 원문을 대조하여 작성한 후 전체 실험을 시작한다.

각 줄의 필드

- `question_id`는 Java 검색 결과의 `Q01` 등과 대응한다.
- `user_input`은 한국어 원 질문이다. 동일한 분쟁 사례를 모든 조건에서 평가한다.
- `search_queries`는 같은 사례에 대응하는 검색어 목록이다. 영어 질의 실험도 원 질문과 정답을 공유한다.
- `reference`는 정책 근거로 답할 수 있는 필수 판단 사항이다.
- `reference_contexts`와 `reference_sources`에는 원문 근거와 출처를 기록한다. 초기 공식 RAGAS LLM 기반 두 지표는 `reference`를 사용하며, 근거 목록은 데이터셋 검토와 추후 IR 평가에 활용한다.

정답이 비어 있거나 검색 결과의 문항이 누락된 경우 API 호출 전에 오류를 반환한다. 특정 문항만 검증하려면 해당 문항만 포함한 별도 정답 JSONL과 대응하는 모든 검색 파일을 지정한다.

## 실행

Java 적재 및 검색을 실행해 `results/baseline.jsonl` 등의 파일을 생성한다. 아래는 `gre-rag-search` 루트에서 실행한다.

```powershell
# 입력과 정답 연결 검증 (API 호출 없음)
.\evaluation\.venv\Scripts\python.exe evaluation/evaluate.py results/baseline.jsonl --validate-only

# 동일한 정답으로 검색 설정 비교
.\evaluation\.venv\Scripts\python.exe evaluation/evaluate.py results/baseline.jsonl results/chunk-200.jsonl --output-dir evaluation/results/chunk-comparison
```

각 평가 조건은 동일한 문항 집합을 포함해야 한다. 다른 실행 결과를 보존하려면 새 `--output-dir`을 지정한다.

## 결과

| 파일 | 내용 |
| --- | --- |
| `evaluation_dataset.jsonl` | 검색 결과와 정답 데이터 결합본 |
| `evaluation_scores.csv` | 문항별 Context Precision, Context Recall, 최소 점수, 진단, 검색 시간, 검색 토큰 수, 오류 |
| `evaluation_comparison.csv` | 조건별 성공 및 오류 수, 성공 문항의 평균 지표, 평균 검색 시간과 토큰 |
| `evaluation_manifest.json` | 모델, 설정, 설치된 라이브러리 버전, 입력 파일 해시 |

RAGAS 점수는 공식 지표를 사용한다. 빈 검색 결과는 검색 실패 품질을 나타내도록 두 지표에 0점을 기록하며, 평가 API 오류는 점수를 비워 오류로 집계한다. 오류가 있는 실행은 종료 코드 1을 반환한다. 진단 기준값 0.8은 강의자료의 진단 컬럼을 반영한 실험용 초기 기준이며 `--diagnosis-threshold`로 조정할 수 있다. 이 기준은 공식 RAGAS의 합격선이 아니다.

평가 기준을 확정할 때 일부 문항을 직접 판정하여 평가 모델의 결과와 비교한다. API를 통한 실제 평가에는 비용이 발생한다.

## 테스트

Python 표준 라이브러리만으로 데이터 결합, 문항 검증, 점수와 진단 동작을 테스트할 수 있다.

```powershell
python -m unittest discover -s evaluation -p 'test_*.py'
```
