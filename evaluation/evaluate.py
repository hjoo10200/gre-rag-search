import argparse
import asyncio
import hashlib
import json
import math
from importlib.metadata import version
from pathlib import Path


JUDGE_MODEL = "gpt-6.2-sol"
REASONING_EFFORT = "medium"
METRICS = ("context_precision", "context_recall")
EVALUATION_DIR = Path(__file__).resolve().parent


def load_jsonl(path):
    with path.open(encoding="utf-8-sig") as file:
        rows = [json.loads(line) for line in file if line.strip()]
    if not rows or any(not isinstance(row, dict) for row in rows):
        raise ValueError(f"Expected non-empty JSONL objects in {path}")
    return rows


def write_jsonl(path, rows):
    with path.open("x", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def require_text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing or invalid {name}")
    return value


def require_text_list(value, name):
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise ValueError(f"Invalid {name}: expected a list of non-empty strings")
    return value


def prepare_dataset(ground_truth, search_files):
    references = {}
    for row in load_jsonl(ground_truth):
        question_id = require_text(row.get("question_id"), "question_id")
        if question_id in references:
            raise ValueError(f"Duplicate reference: {question_id}")
        references[question_id] = row

    dataset = []
    seen = set()
    conditions = {}
    for search_file in search_files:
        for row in load_jsonl(search_file):
            condition = require_text(row.get("condition"), "condition")
            question_id = require_text(row.get("question_id"), "question_id")
            key = (condition, question_id)
            if key in seen:
                raise ValueError(f"Duplicate search result: {key}")
            seen.add(key)
            if question_id not in references:
                raise ValueError(f"Missing reference for {key}")

            reference = references[question_id]
            question = require_text(reference.get("user_input"), f"{question_id}.user_input")
            query = require_text(row.get("query"), f"{key}.query")
            allowed_queries = require_text_list(
                reference.get("search_queries", []), f"{question_id}.search_queries"
            )
            if query != question and query not in allowed_queries:
                raise ValueError(f"Query does not match the reference question: {key}")

            settings = row.get("settings")
            if not isinstance(settings, dict) or not settings:
                raise ValueError(f"Missing search settings: {key}")
            if condition in conditions and conditions[condition][0] != settings:
                raise ValueError(f"Search settings vary within condition: {condition}")
            conditions.setdefault(condition, (settings, set()))[1].add(question_id)

            dataset.append({
                "condition": condition,
                "question_id": question_id,
                "user_input": question,
                "query": query,
                "retrieved_contexts": require_text_list(
                    row.get("retrieved_contexts"), f"{key}.retrieved_contexts"
                ),
                "reference": require_text(reference.get("reference"), f"{question_id}.reference"),
                "reference_contexts": require_text_list(
                    reference.get("reference_contexts", []), f"{question_id}.reference_contexts"
                ),
                "reference_sources": require_text_list(
                    reference.get("reference_sources", []), f"{question_id}.reference_sources"
                ),
                "latency_ms": row.get("latency_ms"),
                "context_tokens": row.get("context_tokens"),
                "settings": settings,
            })

    for condition, (_, question_ids) in conditions.items():
        if question_ids != references.keys():
            missing = sorted(references.keys() - question_ids)
            raise ValueError(f"Incomplete condition {condition}; missing questions: {missing}")
    return dataset


def diagnose(precision, recall, threshold):
    if precision is None or recall is None:
        return "평가 오류"
    if precision < threshold and recall < threshold:
        return "검색 순위 및 필수 근거 점검"
    if recall < threshold:
        return "필수 근거 누락 점검"
    if precision < threshold:
        return "검색 순위 점검"
    return "기준 충족"


async def evaluate_row(row, metrics, threshold):
    sample = {key: row[key] for key in ("user_input", "retrieved_contexts", "reference")}
    result = {name: None for name in METRICS}
    errors = []
    if not sample["retrieved_contexts"]:
        result = dict.fromkeys(METRICS, 0.0)
    else:
        for name, metric in metrics.items():
            try:
                score = float((await metric.ascore(**sample)).value)
                if not math.isfinite(score) or not 0.0 <= score <= 1.0:
                    raise ValueError("Metric score is outside [0, 1]")
                result[name] = score
            except Exception as error:
                errors.append(f"{name}:{type(error).__name__}")

    precision = result["context_precision"]
    recall = result["context_recall"]
    return {
        "condition": row["condition"],
        "question_id": row["question_id"],
        "user_input": row["user_input"],
        "query": row["query"],
        **result,
        "min_score": min(precision, recall) if not errors else None,
        "diagnosis": diagnose(precision, recall, threshold),
        "latency_ms": row["latency_ms"],
        "context_tokens": row["context_tokens"],
        "error": "; ".join(errors),
    }


async def evaluate_dataset(dataset, threshold, output_dir):
    import pandas as pd
    from openai import AsyncOpenAI
    from ragas.llms import llm_factory
    from ragas.metrics.collections import ContextPrecision, ContextRecall

    scores = []
    async with AsyncOpenAI() as client:
        llm = llm_factory(JUDGE_MODEL, client=client, reasoning_effort=REASONING_EFFORT)
        metrics = {
            "context_precision": ContextPrecision(llm=llm),
            "context_recall": ContextRecall(llm=llm),
        }
        for row in dataset:
            scores.append(await evaluate_row(row, metrics, threshold))
            print(f"{row['condition']} / {row['question_id']}: {scores[-1]['diagnosis']}", flush=True)
            pd.DataFrame(scores).to_csv(output_dir / "evaluation_scores.csv", index=False, encoding="utf-8-sig")

    frame = pd.DataFrame(scores)
    successful = frame[frame["error"] == ""]
    summary = frame.groupby("condition", sort=False).agg(
        question_count=("question_id", "size"),
        evaluated_count=("error", lambda values: (values == "").sum()),
        latency_ms=("latency_ms", "mean"),
        context_tokens=("context_tokens", "mean"),
    )
    summary["error_count"] = summary["question_count"] - summary["evaluated_count"]
    summary = summary.join(successful.groupby("condition")[list(METRICS)].mean())
    summary.to_csv(output_dir / "evaluation_comparison.csv", encoding="utf-8-sig")
    print(summary.to_string())
    return bool((summary["error_count"] == 0).all())


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description="GRE 검색 결과에 RAGAS 평가를 실행합니다.")
    parser.add_argument("search_files", type=Path, nargs="+", help="Java 검색 결과 JSONL 파일")
    parser.add_argument("--ground-truth", type=Path, default=EVALUATION_DIR / "data" / "evaluation_questions.jsonl")
    parser.add_argument("--output-dir", type=Path, default=EVALUATION_DIR / "results" / "run-01")
    parser.add_argument("--diagnosis-threshold", type=float, default=0.8)
    parser.add_argument("--validate-only", action="store_true", help="모델 호출 없이 평가 데이터를 확인합니다.")
    args = parser.parse_args()
    if not 0 <= args.diagnosis_threshold <= 1:
        parser.error("--diagnosis-threshold must be in [0, 1]")
    try:
        dataset = prepare_dataset(args.ground_truth, args.search_files)
        print(f"Validated {len(dataset)} search rows in {len({r['condition'] for r in dataset})} conditions")
        if args.validate_only:
            return 0

        args.output_dir.mkdir(parents=True, exist_ok=False)
        write_jsonl(args.output_dir / "evaluation_dataset.jsonl", dataset)
        manifest = {
            "judge_model": JUDGE_MODEL,
            "reasoning_effort": REASONING_EFFORT,
            "diagnosis_threshold": args.diagnosis_threshold,
            "versions": {name: version(name) for name in ("ragas", "openai", "pandas")},
            "inputs": {str(path): file_hash(path) for path in [args.ground_truth, *args.search_files]},
        }
        (args.output_dir / "evaluation_manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        return 0 if asyncio.run(evaluate_dataset(dataset, args.diagnosis_threshold, args.output_dir)) else 1
    except (ValueError, OSError, ImportError) as error:
        parser.exit(2, f"Input/setup error: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
