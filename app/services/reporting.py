import json
from datetime import datetime
from pathlib import Path
from urllib import error, request

from flask import current_app
from app.models import AppSetting


def _clamp(value: float, min_value: float = 0.0, max_value: float = 100.0) -> float:
    return max(min_value, min(max_value, value))


def _round(value: float) -> float:
    return round(float(value), 2)


def _safe_json_load(raw: str):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def _runtime_setting(key: str, default_value: str) -> str:
    setting = AppSetting.query.filter_by(key=key).first()
    return setting.value if setting and setting.value is not None else str(default_value)


def _heuristic_question_eval(question_name: str, question_text: str, answer_text: str, transcript_text: str):
    answer = (answer_text or "").strip()
    transcript = (transcript_text or "").strip()
    combined = f"{answer} {transcript}".strip()

    if not combined:
        score = 12.0
        confidence = 15.0
        accuracy = 10.0
        summary = "No usable answer content captured for this question."
        improvements = [
            "Provide a spoken or typed answer with clear points.",
            "Use structure: context, action, result.",
        ]
        return {
            "question_name": question_name,
            "score_pct": _round(score),
            "confidence_pct": _round(confidence),
            "accuracy_pct": _round(accuracy),
            "summary": summary,
            "improvements": improvements,
        }

    word_count = len(combined.split())
    unique_words = len(set(combined.lower().split()))
    lexical_ratio = unique_words / max(word_count, 1)
    punctuation_points = sum(combined.count(ch) for ch in [".", ",", ";", ":"])
    structure_bonus = min(8.0, punctuation_points * 1.1)

    length_score = _clamp((word_count / 140.0) * 52.0, 0.0, 52.0)
    variety_score = _clamp(lexical_ratio * 24.0, 0.0, 24.0)
    relevance_bonus = 8.0 if any(token in combined.lower() for token in question_name.lower().split()) else 3.5

    score = _clamp(length_score + variety_score + structure_bonus + relevance_bonus)
    confidence = _clamp((len(transcript.split()) / max(word_count, 1)) * 55.0 + (score * 0.45))
    accuracy = _clamp((score * 0.72) + (confidence * 0.28) - (6.0 if word_count < 20 else 0.0))

    summary = (
        f"Response covers the question with {word_count} words and moderate detail. "
        f"Clarity and structure can be improved for stronger impact."
    )
    improvements = [
        "Use STAR format (Situation, Task, Action, Result) for behavioral answers.",
        "Add measurable outcomes and technical specifics.",
        "Keep answer concise and aligned to question intent.",
    ]

    return {
        "question_name": question_name,
        "score_pct": _round(score),
        "confidence_pct": _round(confidence),
        "accuracy_pct": _round(accuracy),
        "summary": summary,
        "improvements": improvements,
    }


def _ollama_question_eval(
    question_name: str,
    question_text: str,
    answer_text: str,
    transcript_text: str,
    base_url: str,
    model: str,
    timeout_sec: int,
):
    base_url = base_url.rstrip("/")

    prompt = (
        "You are an interview evaluator. Return strict JSON only. "
        "Evaluate the candidate response for one question. "
        "Fields required: score_pct (0-100), confidence_pct (0-100), accuracy_pct (0-100), "
        "summary (max 40 words), improvements (array of 3 short bullet strings).\n\n"
        f"Question Name: {question_name}\n"
        f"Question Text: {question_text}\n"
        f"Candidate Answer: {answer_text}\n"
        f"Transcript: {transcript_text}\n"
    )

    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.2,
            "num_predict": 250,
        },
    }

    req = request.Request(
        url=f"{base_url}/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=timeout_sec) as resp:
            data = _safe_json_load(resp.read().decode("utf-8"))
            if not data:
                return None
            response_text = data.get("response", "")
            parsed = _safe_json_load(response_text)
            if not isinstance(parsed, dict):
                return None
            return {
                "question_name": question_name,
                "score_pct": _round(_clamp(parsed.get("score_pct", 0))),
                "confidence_pct": _round(_clamp(parsed.get("confidence_pct", 0))),
                "accuracy_pct": _round(_clamp(parsed.get("accuracy_pct", 0))),
                "summary": str(parsed.get("summary", "")).strip() or "No summary generated.",
                "improvements": [str(item).strip() for item in (parsed.get("improvements") or [])][:3],
            }
    except (error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
        return None


def _llama_cpp_question_eval(
    question_name: str,
    question_text: str,
    answer_text: str,
    transcript_text: str,
    model_path: str,
    n_ctx: int,
    n_threads: int,
):
    if not model_path:
        return None
    path = Path(model_path)
    if not path.exists():
        return None
    try:
        from llama_cpp import Llama  # type: ignore
    except Exception:
        return None

    try:
        llm = Llama(model_path=str(path), n_ctx=n_ctx, n_threads=n_threads, verbose=False)
        prompt = (
            "Return strict JSON only with keys: score_pct, confidence_pct, accuracy_pct, summary, improvements. "
            "Keep improvements as 3 short bullet strings.\n"
            f"Question: {question_name}\n"
            f"Question Text: {question_text}\n"
            f"Answer: {answer_text}\n"
            f"Transcript: {transcript_text}\n"
        )
        out = llm(prompt, max_tokens=280, temperature=0.2)
        text = out.get("choices", [{}])[0].get("text", "")
        parsed = _safe_json_load(text.strip())
        if not isinstance(parsed, dict):
            return None
        return {
            "question_name": question_name,
            "score_pct": _round(_clamp(parsed.get("score_pct", 0))),
            "confidence_pct": _round(_clamp(parsed.get("confidence_pct", 0))),
            "accuracy_pct": _round(_clamp(parsed.get("accuracy_pct", 0))),
            "summary": str(parsed.get("summary", "")).strip() or "No summary generated.",
            "improvements": [str(item).strip() for item in (parsed.get("improvements") or [])][:3],
        }
    except Exception:
        return None


def evaluate_attempt(assessment_title: str, response_items: list[dict]):
    backend = _runtime_setting("LLM_BACKEND", current_app.config.get("LLM_BACKEND", "heuristic")).lower().strip()
    base_url = _runtime_setting("OLLAMA_BASE_URL", current_app.config.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434"))
    model = _runtime_setting("OLLAMA_MODEL", current_app.config.get("OLLAMA_MODEL", "qwen2.5:3b-instruct"))
    timeout_sec = int(_runtime_setting("LLM_TIMEOUT_SECONDS", current_app.config.get("LLM_TIMEOUT_SECONDS", 45)))
    llama_cpp_model_path = _runtime_setting("LLAMA_CPP_MODEL_PATH", current_app.config.get("LLAMA_CPP_MODEL_PATH", ""))
    llama_cpp_n_ctx = int(_runtime_setting("LLAMA_CPP_N_CTX", current_app.config.get("LLAMA_CPP_N_CTX", 2048)))
    llama_cpp_n_threads = int(_runtime_setting("LLAMA_CPP_N_THREADS", current_app.config.get("LLAMA_CPP_N_THREADS", 4)))
    use_ollama = backend == "ollama"
    use_llama_cpp = backend == "llama_cpp"

    question_reports = []
    for item in response_items:
        question_name = item.get("question_name", "Question")
        question_text = item.get("question_text", "")
        answer_text = item.get("answer_text", "")
        transcript_text = item.get("transcript_text", "")

        llm_eval = None
        if use_ollama:
            llm_eval = _ollama_question_eval(
                question_name,
                question_text,
                answer_text,
                transcript_text,
                base_url,
                model,
                timeout_sec,
            )
        elif use_llama_cpp:
            llm_eval = _llama_cpp_question_eval(
                question_name,
                question_text,
                answer_text,
                transcript_text,
                llama_cpp_model_path,
                llama_cpp_n_ctx,
                llama_cpp_n_threads,
            )

        eval_result = llm_eval or _heuristic_question_eval(
            question_name,
            question_text,
            answer_text,
            transcript_text,
        )
        eval_result["question_id"] = item.get("question_id")
        question_reports.append(eval_result)

    if question_reports:
        overall_score = _round(sum(x["score_pct"] for x in question_reports) / len(question_reports))
        overall_confidence = _round(sum(x["confidence_pct"] for x in question_reports) / len(question_reports))
        overall_accuracy = _round(sum(x["accuracy_pct"] for x in question_reports) / len(question_reports))
    else:
        overall_score = overall_confidence = overall_accuracy = 0.0

    strengths = []
    gaps = []
    for report in question_reports:
        if report["score_pct"] >= 70:
            strengths.append(f"{report['question_name']}: good coverage and relevance.")
        elif report["score_pct"] < 45:
            gaps.append(f"{report['question_name']}: answer needs more depth and structure.")

    if not strengths:
        strengths.append("Consistency in attempting all questions can be improved further.")
    if not gaps:
        gaps.append("Add stronger examples and measurable outcomes for higher impact.")

    recommendations = [
        "Use STAR structure for behavioral questions.",
        "State assumptions and tradeoffs clearly in technical answers.",
        "Practice concise speaking with measurable outcomes.",
    ]

    model_used = model if use_ollama else (llama_cpp_model_path if use_llama_cpp else "heuristic-baseline")

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "assessment_title": assessment_title,
        "model_used": model_used,
        "backend": backend,
        "overall_score_pct": overall_score,
        "overall_confidence_pct": overall_confidence,
        "overall_accuracy_pct": overall_accuracy,
        "question_reports": question_reports,
        "strengths": strengths[:4],
        "gaps": gaps[:4],
        "recommendations": recommendations,
    }


def format_report_text(report_data: dict) -> str:
    lines = []
    lines.append("Overall Interview Report")
    lines.append(f"Generated At: {report_data.get('generated_at')}")
    lines.append(f"Assessment: {report_data.get('assessment_title')}")
    lines.append(f"Engine: {report_data.get('backend')} | Model: {report_data.get('model_used')}")
    lines.append("")
    lines.append(
        f"Overall Score: {report_data.get('overall_score_pct', 0)}% | "
        f"Confidence: {report_data.get('overall_confidence_pct', 0)}% | "
        f"Estimated Accuracy: {report_data.get('overall_accuracy_pct', 0)}%"
    )
    lines.append("")
    lines.append("Question-wise Evaluation:")

    for idx, q in enumerate(report_data.get("question_reports", []), start=1):
        lines.append(
            f"{idx}. {q.get('question_name')} | Score {q.get('score_pct')}% | "
            f"Confidence {q.get('confidence_pct')}% | Accuracy {q.get('accuracy_pct')}%"
        )
        lines.append(f"   Summary: {q.get('summary')}")
        for imp in q.get("improvements", []):
            lines.append(f"   - {imp}")

    lines.append("")
    lines.append("Strengths:")
    for s in report_data.get("strengths", []):
        lines.append(f"- {s}")

    lines.append("")
    lines.append("Improvement Areas:")
    for g in report_data.get("gaps", []):
        lines.append(f"- {g}")

    lines.append("")
    lines.append("Recommendations:")
    for r in report_data.get("recommendations", []):
        lines.append(f"- {r}")

    lines.append("")
    lines.append("Note: Confidence and accuracy are estimated evaluation metrics, not ground-truth certainty.")

    return "\n".join(lines)
