import argparse
import os
import shlex
import subprocess
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CHUNK_SIZES = (450, 300, 200)
TOP_K_VALUES = (15, 10, 5)


def run(command, plan_only):
    print(shlex.join(command), flush=True)
    if not plan_only:
        subprocess.run(command, cwd=ROOT, check=True)


def search(run_id, plan_only):
    gradle = "./gradlew.bat" if os.name == "nt" else "./gradlew"
    for chunk_size in CHUNK_SIZES:
        settings = [
            f"--gre.rag.chunk-size={chunk_size}",
            "--gre.rag.min-chunk-size-chars=50",
            f"--spring.ai.vectorstore.pgvector.table-name={run_id}_{chunk_size}",
            "--spring.ai.openai.embedding.model=text-embedding-3-large",
            "--spring.ai.openai.embedding.dimensions=3072",
            "--spring.ai.vectorstore.pgvector.dimensions=3072",
            "--spring.ai.vectorstore.pgvector.distance-type=cosine_distance",
            "--spring.ai.vectorstore.pgvector.index-type=none",
            "--gre.policy.search.similarity-threshold=0.0",
        ]
        run([gradle, "bootRun", "--args=" + " ".join(settings + ["--gre.rag.command=ingest"])], plan_only)
        for top_k in TOP_K_VALUES:
            number = CHUNK_SIZES.index(chunk_size) * len(TOP_K_VALUES) + TOP_K_VALUES.index(top_k) + 1
            condition = f"E{number:02d}"
            arguments = settings + [
                "--gre.rag.command=search",
                f"--gre.policy.search.top-k={top_k}",
                "--gre.rag.query-file=evaluation/data/evaluation_questions.jsonl",
                f"--gre.rag.condition={condition}",
                f"--gre.rag.output=results/{run_id}/{condition}.jsonl",
            ]
            run([gradle, "bootRun", "--args=" + " ".join(arguments)], plan_only)


def evaluate(run_id, plan_only):
    files = [f"results/{run_id}/E{number:02d}.jsonl" for number in range(1, 10)]
    run(["docker", "build", "-t", "gre-rag-evaluation", "evaluation"], plan_only)
    run(
        [
            "docker", "run", "--rm", "-e", "OPENAI_API_KEY",
            "-e", "PYTHONUNBUFFERED=1", "-v", f"{ROOT}:/workspace",
            "gre-rag-evaluation", *files,
            "--output-dir", f"evaluation/results/{run_id}",
        ],
        plan_only,
    )


def main():
    parser = argparse.ArgumentParser(description="Run the GRE RAG retrieval and RAGAS experiment.")
    parser.add_argument("--plan-only", action="store_true", help="Print commands without executing them.")
    parser.add_argument("--evaluate-run", help="Evaluate or resume a previous search run.")
    args = parser.parse_args()

    run_id = args.evaluate_run or datetime.now().strftime("factorial_%Y%m%d_%H%M%S")
    if not args.evaluate_run:
        run(["docker", "compose", "up", "-d", "--wait"], args.plan_only)
        search(run_id, args.plan_only)
    evaluate(run_id, args.plan_only)
    print(f"Results: evaluation/results/{run_id}")


if __name__ == "__main__":
    main()
