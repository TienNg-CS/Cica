"""Automated LLM-as-Judge Evaluation via RAGAS and DeepEval (powered by OpenRouter).

Supports both industry-standard evaluation frameworks using your single OPENROUTER_API_KEY:
  1. RAGAS    : Faithfulness, ResponseRelevancy, LLMContextPrecisionWithoutReference
  2. DeepEval : RAG Triad (FaithfulnessMetric, AnswerRelevancyMetric, ContextualRelevancyMetric)

Install optional eval dependencies first:
    cd backend
    pip install -r requirements-eval.txt

Usage (from backend/):
    # Validate dataset extraction offline (0 API calls, no extra packages needed):
    python tests/eval_ragas_deepeval.py --dry-run

    # Run official RAGAS evaluation via OpenRouter:
    python tests/eval_ragas_deepeval.py --framework ragas --out tests/ragas_report.md

    # Run official DeepEval RAG Triad via OpenRouter:
    python tests/eval_ragas_deepeval.py --framework deepeval --out tests/deepeval_report.md

    # Run BOTH RAGAS + DeepEval and save combined Markdown + JSON reports:
    python tests/eval_ragas_deepeval.py --framework both --out tests/ragas_deepeval_report.md --json tests/ragas_deepeval_report.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai.service import AiChatRequest, handle_chat  # noqa: E402
from app.config import settings  # noqa: E402

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


@dataclass(frozen=True)
class GoldenRagSample:
    query: str
    reference: str
    category: str


GOLDEN_DATASET: list[GoldenRagSample] = [
    GoldenRagSample(
        "Phân biệt đẩy mụn Purging với kích ứng Breakout?",
        "Đẩy mụn (Purging) chỉ xảy ra khi dùng hoạt chất tăng tốc thay da như Retinoids/AHA/BHA, mọc ở vùng hay bị mụn và tự dịu sau 4-6 tuần. Kích ứng (Breakout) mọc ở vùng da mới, kèm ngứa rát đỏ kéo dài và cần ngưng sản phẩm.",
        "troubleshooting",
    ),
    GoldenRagSample(
        "Kem chống nắng bị vón cục khi đánh nền là do đâu?",
        "Vón cục (Pilling) thường do thoa quá dày, chưa đợi lớp dưỡng/chống nắng ráo trước khi đánh nền, chà xát mạnh hoặc xung đột nền Silicone với nền nước/nhiều màng phim polymer.",
        "troubleshooting",
    ),
    GoldenRagSample(
        "Cách phục hồi hàng rào bảo vệ da bị tổn thương?",
        "Ngưng tạm toàn bộ hoạt chất mạnh (AHA, BHA, Retinoids), tối giản routine gồm làm sạch dịu nhẹ pH 5.5, dưỡng phục hồi chứa Ceramide/Panthenol B5/Madecassoside/Ectoin và chống nắng đều đặn.",
        "troubleshooting",
    ),
    GoldenRagSample(
        "Cách nhũ hóa dầu tẩy trang chuẩn để không bị mụn ẩn?",
        "Thoa dầu lên tay và mặt khô, massage nhẹ 30-60 giây, sau đó thêm nước ấm từng chút để nhũ hóa chuyển sang dạng sữa trắng đục rồi rửa sạch kỹ và dùng thêm sữa rửa mặt.",
        "cleansing",
    ),
    GoldenRagSample(
        "SPF 30 và SPF 50 khác nhau thế nào, có cần bôi lại KCN trong nhà không?",
        "SPF 30 chặn khoảng 96.7% UVB còn SPF 50 chặn khoảng 98% UVB. Trong nhà gần cửa kính vẫn có tia UVA xuyên qua nên cần chống nắng nếu ngồi sát cửa sổ hoặc đang trị nám/thâm.",
        "sunscreen",
    ),
    GoldenRagSample(
        "Skin Cycling 4 tối thực hiện như thế nào?",
        "Chu kỳ 4 tối gồm: Tối 1 tẩy da chết hóa học (AHA/BHA), Tối 2 Retinoid, Tối 3 và Tối 4 nghỉ phục hồi dưỡng ẩm thuần, sau đó lặp lại chu kỳ.",
        "routine",
    ),
    GoldenRagSample(
        "Phân biệt thâm đỏ PIE và thâm đen PIH?",
        "PIE là vết hồng/đỏ do giãn mao mạch sau viêm (ấn vào mờ tạm thời), hợp Azelaic Acid/Niacinamide/phục hồi. PIH là vết nâu/đen do tăng sắc tố Melanin, hợp Vitamin C/Arbutin/Tranexamic Acid/chống nắng kỹ.",
        "pigmentation",
    ),
    GoldenRagSample(
        "Thứ tự thoa các bước skincare chuẩn sáng tối là gì?",
        "Nguyên tắc lỏng trước đặc sau, pH thấp trước pH cao: Làm sạch -> Toner/Essence -> Serum/Treatment -> Kem dưỡng khóa ẩm -> Kem chống nắng (chỉ buổi sáng).",
        "routine",
    ),
    GoldenRagSample(
        "Phân biệt viêm da tiếp xúc kích ứng ICD và dị ứng ACD?",
        "ICD chiếm đa số, xảy ra nhanh khi hàng rào da bị tổn thương do nồng độ chất kích ứng cao; ACD là phản ứng miễn dịch muộn (24-72h) với dị nguyên như hương liệu, chất bảo quản, cần tránh hoàn toàn chất gây dị ứng.",
        "allergy",
    ),
    GoldenRagSample(
        "Bụi mịn PM2.5 và ánh sáng xanh ảnh hưởng da thế nào?",
        "PM2.5 gây stress oxy hóa, viêm và lão hóa sớm; ánh sáng xanh (HEV) từ nắng và màn hình có thể kích thích tăng sắc tố ở da sẫm màu, cần làm sạch kỹ cuối ngày, chất chống oxy hóa và chống nắng có Iron Oxides.",
        "lifestyle",
    ),
    GoldenRagSample(
        "So sánh Retinol và Retinal khác nhau điểm nào?",
        "Retinal (Retinaldehyde) chỉ cần 1 bước chuyển hóa thành Retinoic Acid nên tác dụng nhanh và mạnh hơn Retinol (cần 2 bước), đồng thời vẫn êm hơn thuốc kê đơn Tretinoin.",
        "compare",
    ),
    GoldenRagSample(
        "So sánh AHA và BHA cho da dầu mụn?",
        "BHA (Salicylic Acid) tan trong dầu nên đi sâu làm sạch lỗ chân lông, hợp da dầu mụn ẩn/đầu đen; AHA (Glycolic/Lactic) tan trong nước, làm mịn bề mặt và sáng da.",
        "compare",
    ),
    GoldenRagSample(
        "Dùng retinol chung với BHA được không?",
        "Không nên chồng Retinol và BHA trong cùng một buổi tối vì dễ gây quá tải bong rát hàng rào da; nên tách buổi hoặc dùng cách tối theo lịch Skin Cycling.",
        "interaction",
    ),
    GoldenRagSample(
        "Niacinamide là gì?",
        "Niacinamide (Vitamin B3) là hoạt chất đa năng giúp kiềm dầu, hỗ trợ hàng rào da, làm dịu đỏ và cải thiện thâm/lỗ chân lông ở nồng độ tối ưu 2-5%.",
        "active",
    ),
    GoldenRagSample(
        "How do I repair a damaged skin barrier?",
        "Pause strong exfoliants and retinoids, switch to a gentle low-pH cleanser, apply barrier-repair moisturizers with ceramides/panthenol/centella, and wear sunscreen daily.",
        "bilingual_en",
    ),
]


def build_eval_samples(*, limit: int | None = None) -> list[dict[str, Any]]:
    """Run live handle_chat over the Golden Dataset and package (query, response, contexts, reference)."""
    cases = GOLDEN_DATASET[:limit] if limit else GOLDEN_DATASET
    samples: list[dict[str, Any]] = []
    for item in cases:
        res = handle_chat(
            AiChatRequest(message=item.query),
            session=None,
            lang="vi",
            auto_lang=True,
        )
        contexts = [
            f"[{c.doc_id}] {c.title} ({c.section}): {c.excerpt}"
            for c in res.citations
            if c.excerpt
        ]
        if not contexts and res.interactions:
            contexts = [
                f"{f.active_a} + {f.active_b} ({f.level}): {f.mechanism} | {f.guide}"
                for f in res.interactions
            ]
        samples.append(
            {
                "category": item.category,
                "user_input": item.query,
                "response": res.reply,
                "retrieved_contexts": contexts or ["(No retrieved context)"],
                "reference": item.reference,
                "intent": res.intent,
                "llm_used": res.llm_used,
            }
        )
    return samples


def run_ragas(samples: list[dict[str, Any]], *, judge_model: str, embed_model: str) -> dict[str, Any]:
    if not settings.openrouter_api_key:
        raise RuntimeError("OPENROUTER_API_KEY is required in backend/.env to run RAGAS LLM-as-Judge.")
    try:
        from langchain_openai import ChatOpenAI, OpenAIEmbeddings
        from ragas import EvaluationDataset, SingleTurnSample, evaluate
        from ragas.embeddings import LangchainEmbeddingsWrapper
        from ragas.llms import LangchainLLMWrapper
        from ragas.metrics import Faithfulness, LLMContextPrecisionWithoutReference, ResponseRelevancy
    except ImportError as exc:
        raise RuntimeError(
            "RAGAS dependencies are not installed. Run: pip install -r requirements-eval.txt"
        ) from exc

    llm = ChatOpenAI(
        model=judge_model,
        api_key=settings.openrouter_api_key,
        base_url=OPENROUTER_BASE_URL,
        temperature=0.0,
    )
    embeddings = OpenAIEmbeddings(
        model=embed_model,
        api_key=settings.openrouter_api_key,
        base_url=OPENROUTER_BASE_URL,
    )
    evaluator_llm = LangchainLLMWrapper(llm)
    evaluator_emb = LangchainEmbeddingsWrapper(embeddings)

    dataset = EvaluationDataset(
        samples=[
            SingleTurnSample(
                user_input=s["user_input"],
                response=s["response"],
                retrieved_contexts=s["retrieved_contexts"],
                reference=s["reference"],
            )
            for s in samples
        ]
    )
    metrics = [
        Faithfulness(llm=evaluator_llm),
        ResponseRelevancy(llm=evaluator_llm, embeddings=evaluator_emb),
        LLMContextPrecisionWithoutReference(llm=evaluator_llm),
    ]
    result = evaluate(dataset=dataset, metrics=metrics, llm=evaluator_llm, embeddings=evaluator_emb)
    df = result.to_pandas()

    metric_cols = [c for c in df.columns if c not in ("user_input", "response", "retrieved_contexts", "reference")]
    averages: dict[str, float] = {}
    for col in metric_cols:
        vals = [float(v) for v in df[col].dropna().tolist()]
        averages[col] = round(sum(vals) / len(vals), 4) if vals else 0.0

    per_case: list[dict[str, Any]] = []
    for idx, row in df.iterrows():
        entry: dict[str, Any] = {
            "query": samples[idx]["user_input"],
            "category": samples[idx]["category"],
        }
        for col in metric_cols:
            val = row[col]
            entry[col] = round(float(val), 4) if val == val else None
        per_case.append(entry)

    return {
        "framework": "ragas",
        "judge_model": judge_model,
        "embed_model": embed_model,
        "total_cases": len(samples),
        "averages": averages,
        "cases": per_case,
    }


def run_deepeval(samples: list[dict[str, Any]], *, judge_model: str, threshold: float = 0.7) -> dict[str, Any]:
    if not settings.openrouter_api_key:
        raise RuntimeError("OPENROUTER_API_KEY is required in backend/.env to run DeepEval LLM-as-Judge.")
    try:
        from deepeval.metrics import AnswerRelevancyMetric, ContextualRelevancyMetric, FaithfulnessMetric
        from deepeval.models import OpenAIModel
        from deepeval.test_case import LLMTestCase
    except ImportError as exc:
        raise RuntimeError(
            "DeepEval is not installed. Run: pip install -r requirements-eval.txt"
        ) from exc

    judge = OpenAIModel(
        model=judge_model,
        api_key=settings.openrouter_api_key,
        base_url=OPENROUTER_BASE_URL,
        temperature=0.0,
    )
    faith_m = FaithfulnessMetric(threshold=threshold, model=judge, include_reason=True)
    rel_m = AnswerRelevancyMetric(threshold=threshold, model=judge, include_reason=True)
    ctx_m = ContextualRelevancyMetric(threshold=threshold, model=judge, include_reason=True)

    per_case: list[dict[str, Any]] = []
    f_scores: list[float] = []
    r_scores: list[float] = []
    c_scores: list[float] = []

    for s in samples:
        tc = LLMTestCase(
            input=s["user_input"],
            actual_output=s["response"],
            retrieval_context=s["retrieved_contexts"],
            expected_output=s["reference"],
        )
        faith_m.measure(tc)
        rel_m.measure(tc)
        ctx_m.measure(tc)
        fs = round(float(faith_m.score or 0.0), 4)
        rs = round(float(rel_m.score or 0.0), 4)
        cs = round(float(ctx_m.score or 0.0), 4)
        f_scores.append(fs)
        r_scores.append(rs)
        c_scores.append(cs)
        per_case.append(
            {
                "query": s["user_input"],
                "category": s["category"],
                "faithfulness": fs,
                "answer_relevancy": rs,
                "contextual_relevancy": cs,
                "passed": bool(faith_m.is_successful() and rel_m.is_successful() and ctx_m.is_successful()),
                "faithfulness_reason": (faith_m.reason or "")[:160],
            }
        )

    n = max(1, len(per_case))
    return {
        "framework": "deepeval",
        "judge_model": judge_model,
        "threshold": threshold,
        "total_cases": len(per_case),
        "pass_rate": round(sum(1 for c in per_case if c["passed"]) / n, 4),
        "averages": {
            "faithfulness": round(sum(f_scores) / n, 4),
            "answer_relevancy": round(sum(r_scores) / n, 4),
            "contextual_relevancy": round(sum(c_scores) / n, 4),
        },
        "cases": per_case,
    }


def render_markdown(reports: list[dict[str, Any]]) -> str:
    lines = ["# SkinRoutine AI — Automated LLM-as-Judge Report (RAGAS / DeepEval)", ""]
    for rep in reports:
        fw = rep["framework"].upper()
        lines.append(f"## {fw} Results (`{rep['judge_model']}` · {rep['total_cases']} cases)")
        lines.append("")
        for k, v in rep["averages"].items():
            lines.append(f"- **{k}**: `{v:.4f}` (`{v * 100:.1f}%`)")
        if "pass_rate" in rep:
            lines.append(f"- **Triad Pass Rate (≥ {rep['threshold']})**: **`{rep['pass_rate'] * 100:.1f}%`**")
        lines.append("")
        metric_keys = list(rep["averages"].keys())
        header = "| # | Category | Query | " + " | ".join(metric_keys) + " |"
        sep = "|---|---|---|" + "|".join(["---"] * len(metric_keys)) + "|"
        lines.extend([header, sep])
        for idx, c in enumerate(rep["cases"], 1):
            q = c["query"].replace("|", "\\|")
            vals = " | ".join(f"{c.get(k, 'N/A')}" for k in metric_keys)
            lines.append(f"| {idx} | `{c['category']}` | {q} | {vals} |")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run RAGAS and/or DeepEval LLM-as-Judge on SkinRoutine AI.")
    parser.add_argument("--framework", choices=("ragas", "deepeval", "both"), default="ragas")
    parser.add_argument("--model", default="", help="Override OpenRouter judge model (default: AI_CHAT_MODEL).")
    parser.add_argument("--embed-model", default="", help="Override OpenRouter embedding model (default: AI_EMBEDDING_MODEL).")
    parser.add_argument("--limit", type=int, default=0, help="Evaluate only the first N samples (0 = all 15).")
    parser.add_argument("--dry-run", action="store_true", help="Verify sample generation offline without calling RAGAS/DeepEval.")
    parser.add_argument("--out", default="", help="Write Markdown report to this path.")
    parser.add_argument("--json", default="", help="Write raw JSON report to this path.")
    args = parser.parse_args()

    samples = build_eval_samples(limit=args.limit or None)
    if args.dry_run:
        print(f"[DRY-RUN OK] Built {len(samples)} evaluation samples:")
        for i, s in enumerate(samples, 1):
            print(f"  {i:02d}. [{s['category']}] intent={s['intent']} contexts={len(s['retrieved_contexts'])} reply_len={len(s['response'])}")
        return 0

    judge_model = args.model or settings.ai_chat_model
    embed_model = args.embed_model or settings.ai_embedding_model or "google/gemini-embedding-001"
    reports: list[dict[str, Any]] = []

    if args.framework in ("ragas", "both"):
        rep_r = run_ragas(samples, judge_model=judge_model, embed_model=embed_model)
        reports.append(rep_r)
        print(f"=== RAGAS SUMMARY ({judge_model}) ===")
        for k, v in rep_r["averages"].items():
            print(f"  {k}: {v:.4f} ({v * 100:.1f}%)")

    if args.framework in ("deepeval", "both"):
        rep_d = run_deepeval(samples, judge_model=judge_model)
        reports.append(rep_d)
        print(f"=== DEEPEVAL RAG TRIAD SUMMARY ({judge_model}) ===")
        for k, v in rep_d["averages"].items():
            print(f"  {k}: {v:.4f} ({v * 100:.1f}%)")
        print(f"  pass_rate: {rep_d['pass_rate'] * 100:.1f}%")

    if args.out:
        Path(args.out).write_text(render_markdown(reports), encoding="utf-8")
        print(f"Saved Markdown report -> {args.out}")
    if args.json:
        Path(args.json).write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Saved JSON report -> {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
