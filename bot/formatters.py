from __future__ import annotations


def money(x: float | None) -> str:
    return f"{x:.6f} ₽" if x is not None else "—"


def ranking_text(classification, ranked) -> str:
    lines = [
        f"<b>Категория:</b> {classification.category} ({classification.confidence:.0%})",
        f"<b>Источник классификации:</b> {classification.source}",
        "",
        "<b>TOP-10 цена/качество</b>",
    ]
    if not ranked:
        lines.append("Нет моделей с актуальными ценами. Проверьте синхронизацию.")
        return "\n".join(lines)
    for i, c in enumerate(ranked, 1):
        lines.append(
            f"{i}. <b>{c.model_id}</b> — ≈{money(c.estimated_cost_rub)} / score {c.quality_score:.1f}"
            f" → <b>{c.adjusted_cost:.6f}</b>\n   in {c.input_tokens}, out≈{c.predicted_output_tokens}"
        )
    return "\n".join(lines)
