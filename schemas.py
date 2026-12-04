"""Contratos de entrada e saída; nenhuma chamada a provedor de IA."""

from typing import Annotated, Self
import unicodedata

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

Text = Annotated[str, Field(min_length=1, max_length=12000)]
def meaningful_term(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    if not "".join(c for c in normalized if not unicodedata.combining(c)).strip():
        raise ValueError("O termo precisa de conteúdo após normalização.")
    return value


Term = Annotated[str, Field(min_length=1, max_length=120), AfterValidator(meaningful_term)]
NonNegative = Annotated[float, Field(ge=0, le=1e12)]


class Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class Policy(Model):
    required_terms: list[Term] = Field(default_factory=list, max_length=40)
    forbidden_terms: list[Term] = Field(default_factory=list, max_length=40)
    require_handoff: bool = False
    handoff_terms: list[Term] = Field(
        default_factory=lambda: ["equipe de atendimento", "atendente humano"],
        min_length=1,
        max_length=40,
    )

    @model_validator(mode="after")
    def require_rule(self) -> Self:
        if not (self.required_terms or self.forbidden_terms or self.require_handoff):
            raise ValueError("Informe pelo menos uma regra de avaliação.")
        return self


class Usage(Model):
    input_tokens: int = Field(ge=0, le=1_000_000_000, strict=True)
    output_tokens: int = Field(ge=0, le=1_000_000_000, strict=True)
    input_usd_per_million: float = Field(ge=0, le=10000)
    output_usd_per_million: float = Field(ge=0, le=10000)


class EvaluationCase(Model):
    case_id: str = Field(min_length=1, max_length=100)
    response: Text
    policy: Policy
    latency_ms: NonNegative | None = None
    usage: Usage | None = None


class Batch(Model):
    cases: list[EvaluationCase] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        ids = [case.case_id for case in self.cases]
        if len(set(ids)) != len(ids):
            raise ValueError("case_id deve ser único no lote.")
        return self


class EvaluationResult(Model):
    case_id: str
    passed: bool
    score: float
    missing_terms: list[str]
    forbidden_matches: list[str]
    handoff_detected: bool
    checks: dict[str, bool]
    latency_ms: float | None
    estimated_cost_usd: float | None


class BatchSummary(Model):
    total: int
    passed: int
    failed: int
    pass_rate: float
    average_score: float
    latency_samples: int
    latency_p50_ms: float | None
    latency_p95_ms: float | None
    cost_samples: int
    known_total_cost_usd: float | None


class BatchResult(Model):
    results: list[EvaluationResult]
    summary: BatchSummary
