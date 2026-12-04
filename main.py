"""Execute: uvicorn main:app --host 127.0.0.1 --port 8000."""

from fastapi import FastAPI

from evaluator import evaluate, evaluate_batch
from schemas import Batch, BatchResult, EvaluationCase, EvaluationResult

app = FastAPI(
    title="Support Eval API",
    version="0.1.0",
    description="Verificações lexicais para respostas de atendimento geradas por IA.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": "0.1.0"}


@app.post("/v1/evaluate", response_model=EvaluationResult)
def evaluate_response(case: EvaluationCase) -> EvaluationResult:
    return evaluate(case)


@app.post("/v1/evaluate/batch", response_model=BatchResult)
def evaluate_responses(batch: Batch) -> BatchResult:
    return evaluate_batch(batch)
