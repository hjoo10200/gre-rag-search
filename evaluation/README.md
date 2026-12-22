# GRE RAGAS 검색 품질 평가

Java에서 생성한 `results/<condition>.jsonl`과 정책 원문 기반 정답을 결합해 RAGAS의 Context Precision, Context Recall을 평가한다. 모든 검색 조건에서 GPT-6.2 Sol(`medium` reasoning)을 사용한다.

## 실행

`data/evaluation_questions.jsonl`에 문항별 정답(`reference`)과 정책 근거를 작성한다. 정답은 한국어 원 질문과 연결되며, 영어 검색어를 사용한 실험도 같은 정답으로 평가한다. 작성된 정답이 있는 문항만 평가하므로 조건을 비교할 때 동일한 문항을 검색해야 한다.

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

검색 결과가 없는 문항은 검색 품질 지표에 0점을 기록한다. 진단에 적용하는 기본값 0.8은 실험용 기준이며 `--diagnosis-threshold`로 조정할 수 있다. 모델 호출에 오류가 발생하면 실행이 중단된다. 새 실행에는 다른 `--output-dir`을 사용한다.
