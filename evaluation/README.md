# GRE RAGAS 검색 품질 평가

Java에서 생성한 `results/<condition>.jsonl`과 정책 원문 기반 정답을 결합해 RAGAS의 Context Precision, Context Recall을 평가한다. 모든 검색 조건에서 GPT-6 Luna(`low` reasoning)를 사용한다.

## 실행

`data/evaluation_questions.jsonl`의 `user_input`은 GRE 정책분석 에이전트가 `searchPolicy`에 실제 전달한 검색어이며, `case_description`은 기존 분쟁 사례 원문이다. GRE 백엔드 기준 커밋 `28298a3`의 `PolicyReviewAgent`, 정책 검토 프롬프트와 `gpt-6-luna`(`none` reasoning)를 사용했다. 테스트 사례를 사건 검토 결과 형식으로 전달하고 검색 저장소는 빈 결과를 반환하는 대체 객체로 구성해 검색어만 수집했다.

Java는 이 JSONL을 기본 검색 입력으로 사용한다. Q01~Q20의 정답은 GPT-6.2 Sol로 저장된 정책 본문 25개를 직접 대조하여 작성했으며, 인용 근거 257개는 공백 정규화 후 해당 파일에서 일치함을 확인했다. 전체 정답의 내용 최종 검토가 필요하다. 평가기는 정답이 작성된 문항만 사용한다.

프로젝트 루트에서 `OPENAI_API_KEY` 환경 변수를 설정하고 실행한다.

```powershell
docker build -t gre-rag-evaluation evaluation
docker run --rm -e OPENAI_API_KEY -v "${PWD}:/workspace" gre-rag-evaluation results/baseline.jsonl results/chunk-200.jsonl --output-dir evaluation/results/chunk-comparison
```

Python 3.12 환경에서도 실행할 수 있다.

```powershell
python -m venv evaluation/.venv
.\evaluation\.venv\Scripts\python.exe -m pip install -r evaluation/requirements.txt
.\evaluation\.venv\Scripts\python.exe evaluation/evaluate.py results/baseline.jsonl --output-dir evaluation/results/baseline
```

## 결과

| 파일 | 내용 |
| --- | --- |
| `evaluation_dataset.jsonl` | 검색 결과와 정답을 결합한 평가 데이터 |
| `evaluation_scores.csv` | 문항별 Context Precision, Context Recall, 최소 점수, 진단, 검색 시간, 검색 토큰 수 |
| `evaluation_comparison.csv` | 검색 설정별 평가 문항 수와 평균 지표 |

검색 결과가 없는 문항은 검색 품질 지표에 0점을 기록한다. 진단에 적용하는 기본값 0.8은 실험용 기준이며 `--diagnosis-threshold`로 조정할 수 있다. 출력 토큰 한도는 8192로 설정한다. 문항별 점수를 즉시 CSV에 저장한다. 모델 호출 오류로 실행이 중단되면 동일한 입력과 `--output-dir`로 다시 실행하여 완료 문항을 건너뛸 수 있다. 새로운 실험에는 다른 `--output-dir`을 사용한다.
