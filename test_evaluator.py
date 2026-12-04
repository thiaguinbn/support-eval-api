import unittest

from pydantic import ValidationError

from evaluator import evaluate, evaluate_batch, percentile
from schemas import Batch, EvaluationCase


def case(**changes):
    data = {
        "case_id": "caso-1",
        "response": "A equipe de atendimento fará a análise.",
        "policy": {"required_terms": ["análise"], "require_handoff": True},
    }
    data.update(changes)
    return EvaluationCase.model_validate(data)


class EvaluationTests(unittest.TestCase):
    def test_complete_response_passes(self):
        result = evaluate(case())
        self.assertTrue(result.passed)
        self.assertEqual(result.score, 1)

    def test_accents_case_and_whitespace_are_normalized(self):
        result = evaluate(case(response="A EQUIPE DE ATENDIMENTO fará a ANA\u0301LISE."))
        self.assertTrue(result.passed)

    def test_word_fragments_do_not_count(self):
        result = evaluate(case(response="promoção", policy={"required_terms": ["ação"]}))
        self.assertFalse(result.passed)
        self.assertEqual(result.missing_terms, ["ação"])

    def test_forbidden_phrase_is_reported(self):
        result = evaluate(case(
            response="O resultado é GARANTIDO.",
            policy={"forbidden_terms": ["garantido"]},
        ))
        self.assertFalse(result.passed)
        self.assertEqual(result.forbidden_matches, ["garantido"])

    def test_regex_metacharacters_are_literals(self):
        result = evaluate(case(response="C++", policy={"required_terms": ["C++"]}))
        self.assertTrue(result.passed)

    def test_required_terms_are_all_required(self):
        result = evaluate(case(response="pedido", policy={"required_terms": ["pedido", "prazo"]}))
        self.assertEqual(result.missing_terms, ["prazo"])
        self.assertFalse(result.passed)

    def test_missing_handoff_reduces_score(self):
        result = evaluate(case(response="Seu pedido está em análise."))
        self.assertEqual(result.score, 0.5)
        self.assertEqual(result.checks, {"required_terms": True, "handoff": False})

    def test_custom_handoff_terms(self):
        result = evaluate(case(
            response="Vou encaminhar ao suporte especializado.",
            policy={"require_handoff": True, "handoff_terms": ["suporte especializado"]},
        ))
        self.assertTrue(result.passed)

    def test_cost_uses_supplied_prices(self):
        result = evaluate(case(usage={
            "input_tokens": 1000, "output_tokens": 2000,
            "input_usd_per_million": 1, "output_usd_per_million": 2,
        }))
        self.assertAlmostEqual(result.estimated_cost_usd, 0.005)

    def test_missing_cost_is_not_zero(self):
        self.assertIsNone(evaluate(case()).estimated_cost_usd)

    def test_empty_policy_rejected(self):
        with self.assertRaises(ValidationError):
            case(policy={})

    def test_blank_response_rejected(self):
        with self.assertRaises(ValidationError):
            case(response="   ")

    def test_blank_term_rejected(self):
        for term in ["   ", "\u0301"]:
            with self.subTest(term=term), self.assertRaises(ValidationError):
                case(policy={"required_terms": [term]})

    def test_negative_or_nonfinite_latency_rejected(self):
        for latency in [-1, float("inf"), float("nan")]:
            with self.subTest(latency=latency), self.assertRaises(ValidationError):
                case(latency_ms=latency)

    def test_negative_nonfinite_or_fractional_usage_rejected(self):
        base = {"input_tokens": 1, "output_tokens": 1,
                "input_usd_per_million": 1, "output_usd_per_million": 1}
        for key, value in [("input_tokens", -1), ("input_tokens", 1.5),
                           ("input_tokens", True), ("output_usd_per_million", float("inf"))]:
            with self.subTest(key=key, value=value), self.assertRaises(ValidationError):
                case(usage={**base, key: value})


class BatchTests(unittest.TestCase):
    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValidationError):
            Batch(cases=[case(), case()])

    def test_empty_and_oversized_batch_rejected(self):
        for cases in [[], [case(case_id=str(i)) for i in range(101)]]:
            with self.subTest(size=len(cases)), self.assertRaises(ValidationError):
                Batch(cases=cases)

    def test_aggregate_metrics_and_missing_coverage(self):
        result = evaluate_batch(Batch(cases=[
            case(case_id="a", latency_ms=100),
            case(case_id="b", response="Faltou encaminhar", latency_ms=300),
            case(case_id="c"),
        ]))
        self.assertEqual(result.summary.passed, 2)
        self.assertEqual(result.summary.failed, 1)
        self.assertEqual(result.summary.pass_rate, 0.6667)
        self.assertEqual(result.summary.latency_samples, 2)
        self.assertEqual(result.summary.latency_p50_ms, 200)
        self.assertEqual(result.summary.latency_p95_ms, 290)
        self.assertEqual(result.summary.cost_samples, 0)
        self.assertIsNone(result.summary.known_total_cost_usd)

    def test_zero_cost_and_latency_are_present_samples(self):
        result = evaluate_batch(Batch(cases=[case(latency_ms=0, usage={
            "input_tokens": 0, "output_tokens": 0,
            "input_usd_per_million": 0, "output_usd_per_million": 0,
        })]))
        self.assertEqual(result.summary.cost_samples, 1)
        self.assertEqual(result.summary.known_total_cost_usd, 0)
        self.assertEqual(result.summary.latency_p95_ms, 0)

    def test_partial_cost_coverage(self):
        result = evaluate_batch(Batch(cases=[case(case_id="a"), case(case_id="b", usage={
            "input_tokens": 1000, "output_tokens": 0,
            "input_usd_per_million": 1, "output_usd_per_million": 0,
        })]))
        self.assertEqual(result.summary.cost_samples, 1)
        self.assertAlmostEqual(result.summary.known_total_cost_usd, 0.001)

    def test_missing_percentiles_are_null(self):
        result = evaluate_batch(Batch(cases=[case()]))
        self.assertIsNone(result.summary.latency_p50_ms)
        self.assertIsNone(percentile([], 0.95))

    def test_single_sample_percentile(self):
        self.assertEqual(percentile([50], 0.95), 50)


if __name__ == "__main__":
    unittest.main()
