import argparse
from pathlib import Path

import pandas as pd
from openai import OpenAI
from ragas.llms import llm_factory
from ragas.metrics.collections import ContextPrecision, ContextRecall


def load_dataset(search_files, ground_truth):
    # Java 검색 결과와 정답 데이터셋을 문항 ID로 결합한다.
    search_results = pd.concat(
        [pd.read_json(path, lines=True) for path in search_files], ignore_index=True
    )
    references = pd.read_json(ground_truth, lines=True)
    references = references[references["reference"].fillna("").str.strip().ne("")]
    return search_results.merge(references, on="question_id")


def evaluate_dataset(dataset, diagnosis_threshold, score_file):
    # 모든 검색 조건에 동일한 평가 모델과 RAGAS 지표를 사용한다.
    scores = pd.read_csv(score_file).to_dict("records") if score_file.exists() else []
    completed = {(score["condition"], score["question_id"]) for score in scores}
    with OpenAI() as client:
        llm = llm_factory("gpt-6-luna", client=client, reasoning_effort="low", max_tokens=8192)
        precision = ContextPrecision(llm=llm)
        recall = ContextRecall(llm=llm)

        for row in dataset.itertuples(index=False):
            if (row.condition, row.question_id) in completed:
                continue
            sample = {
                "user_input": row.user_input,
                "retrieved_contexts": row.retrieved_contexts,
                "reference": row.reference,
            }
            if row.retrieved_contexts:
                precision_score = float(precision.score(**sample).value)
                recall_score = float(recall.score(**sample).value)
            else:
                precision_score = recall_score = 0.0

            diagnosis = []
            if precision_score < diagnosis_threshold:
                diagnosis.append("검색 순위 점검")
            if recall_score < diagnosis_threshold:
                diagnosis.append("필수 근거 누락 점검")

            score = {
                "condition": row.condition,
                "question_id": row.question_id,
                "user_input": row.user_input,
                "query": row.query,
                "context_precision": precision_score,
                "context_recall": recall_score,
                "min_score": min(precision_score, recall_score),
                "diagnosis": " / ".join(diagnosis) or "기준 충족",
                "latency_ms": row.latency_ms,
                "context_tokens": row.context_tokens,
            }
            pd.DataFrame([score]).to_csv(
                score_file, mode="a", header=not score_file.exists(), index=False, encoding="utf-8-sig"
            )
            scores.append(score)
            print(f"{row.condition} / {row.question_id}: {precision_score:.3f}, {recall_score:.3f}")
    return pd.DataFrame(scores)


def save_results(results, output_dir):
    # 문항별 점수와 검색 설정별 평균을 저장한다.
    results.to_csv(output_dir / "evaluation_scores.csv", index=False, encoding="utf-8-sig")
    summary = results.groupby("condition", as_index=False).agg(
        question_count=("question_id", "count"),
        context_precision=("context_precision", "mean"),
        context_recall=("context_recall", "mean"),
        latency_ms=("latency_ms", "mean"),
        context_tokens=("context_tokens", "mean"),
    )
    summary.to_csv(output_dir / "evaluation_comparison.csv", index=False, encoding="utf-8-sig")
    print(summary.to_string(index=False))


def main():
    evaluation_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="GRE RAG 검색 품질 평가")
    parser.add_argument("search_files", type=Path, nargs="+")
    parser.add_argument("--ground-truth", type=Path, default=evaluation_dir / "data/evaluation_questions.jsonl")
    parser.add_argument("--output-dir", type=Path, default=evaluation_dir / "results/run-01")
    parser.add_argument("--diagnosis-threshold", type=float, default=0.8)
    args = parser.parse_args()

    dataset = load_dataset(args.search_files, args.ground_truth)
    print(f"평가 대상: {len(dataset)}건")
    if dataset.empty:
        return

    args.output_dir.mkdir(parents=True, exist_ok=True)
    dataset_file = args.output_dir / "evaluation_dataset.jsonl"
    dataset_json = dataset.to_json(orient="records", lines=True, force_ascii=False)
    if dataset_file.exists() and dataset_file.read_text(encoding="utf-8") != dataset_json:
        raise ValueError("기존 평가 데이터와 다릅니다. 새 output-dir을 지정하세요.")
    dataset_file.write_text(dataset_json, encoding="utf-8")
    results = evaluate_dataset(dataset, args.diagnosis_threshold, args.output_dir / "evaluation_scores.csv")
    save_results(results, args.output_dir)


if __name__ == "__main__":
    main()
