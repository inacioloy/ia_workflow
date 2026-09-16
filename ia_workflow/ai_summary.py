"""Geração de título/resumo por IA a partir de uma gravação (`iaw create --recording`).

Extraído do `cli.py` para ser reaproveitado tanto pela CLI (`iaw finish-task`,
`iaw finish-evidence` — interativo, com `Confirm.ask`) quanto pela API da GUI
(`iaw gui` — sem interação, só o melhor-esforço com timeout).
"""

from __future__ import annotations

import logging
import re
from typing import Callable

from . import config_manager as cfg
from .engines import build_engine, get_engine

logger = logging.getLogger(__name__)

# Tempo máximo (segundos) esperando o motor de IA gerar título/resumo — nunca
# deve travar o encerramento da tarefa.
SUGGEST_TIMEOUT = 60


def clean_summary(text: str) -> str:
    """Limpa o resumo: remove prefixos markdown e limita o tamanho."""
    text = (text or "").strip()
    text = re.sub(
        r"^(\*\*)?(resumo|summary)(\*\*)?\s*[:：]\s*",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()
    text = re.sub(r"^[#>*\-_\s]+", "", text).strip()
    if len(text) > 400:
        text = text[:400].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"
    return text


def clean_title(text: str) -> str:
    """Limpa o título sugerido: remove prefixos markdown e limita o tamanho."""
    text = (text or "").strip()
    text = re.sub(
        r"^(\*\*)?(t[ií]tulo|title)(\*\*)?\s*[:：]\s*",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()
    text = re.sub(r"^[#>*\-_\s]+", "", text).strip()
    text = text.strip("\"'`")
    if len(text) > 120:
        text = text[:120].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"
    return text


def parse_title_summary(output: str) -> tuple[str, str]:
    """Extrai ``(título, resumo)`` de uma resposta ``TÍTULO: ... RESUMO: ...``.

    Se o modelo não seguir o formato pedido, o texto inteiro é tratado como
    resumo (e o título fica vazio, mantendo o título atual do work item).
    """
    text = (output or "").strip()
    title_re = re.compile(
        r"(?:^|\n)\s*(?:\*\*)?\s*(?:t[ií]tulo|title)\s*(?:\*\*)?\s*[:：]\s*"
        r"(.+?)(?=\n\s*(?:\*\*)?\s*(?:resumo|summary)\s*(?:\*\*)?\s*[:：]|\Z)",
        re.IGNORECASE | re.DOTALL,
    )
    summary_re = re.compile(
        r"(?:^|\n)\s*(?:\*\*)?\s*(?:resumo|summary)\s*(?:\*\*)?\s*[:：]\s*(.+)",
        re.IGNORECASE | re.DOTALL,
    )
    title = ""
    m = title_re.search(text)
    if m:
        title = clean_title(m.group(1))
    s = summary_re.search(text)
    summary = clean_summary(s.group(1)) if s else clean_summary(text)
    return title, summary


def suggest_title_and_summary(
    activity: str,
    shots: list[str],
    *,
    on_progress: Callable[[str], None] | None = None,
) -> tuple[str, str]:
    """Sugere ``(título, resumo)`` a partir dos screenshots (visão) e/ou do texto.

    Melhor-esforço, mas tenta preencher os DOIS campos: se a chamada por
    visão (screenshots) render resumo mas o modelo não seguiu o formato
    pedido para o título (ou vice-versa), tenta completar o que faltou com a
    chamada de texto (motor padrão) em vez de desistir assim que a primeira
    chamada "tiver sucesso" — sucesso da chamada não é o mesmo que ter
    conseguido extrair os dois campos. Nunca propaga erro (falha vira log +
    campo vazio); ``on_progress``, se informado, recebe mensagens de status
    (ex.: para imprimir no console da CLI — a API da GUI não passa nada).
    """
    title, summary = "", ""

    if shots:
        try:
            engine = get_engine(
                "antigravity",
                model=cfg.get("recording_summary_model") or None,
                skip_permissions=cfg.get("antigravity_skip_permissions", True),
            )
            paths = "\n".join(f"- {p}" for p in shots)
            prompt = (
                "Abra cada screenshot abaixo com a ferramenta view_file e produza:\n"
                "1) um TÍTULO curto (máximo 10 palavras) que resuma a tarefa realizada;\n"
                "2) um RESUMO impessoal e curto, em pt-BR, no máximo 3 frases curtas, "
                "no estilo 'Foi feito X. Foi implementado Y. Foi encaminhado Z.'.\n"
                "Não use primeira pessoa ('eu', 'você'), não descreva as imagens, "
                "não repita títulos de janela. Seja direto e objetivo.\n\n"
                "Responda EXATAMENTE neste formato (nada antes nem depois):\n"
                "TÍTULO: <título curto>\n"
                "RESUMO: <resumo>\n\n"
                "Screenshots em ordem cronológica:\n"
                f"{paths}\n\n"
                "Janelas ativas (contexto auxiliar):\n"
                f"{activity or '(sem registro)'}"
            )
            if on_progress:
                on_progress("Gerando título e resumo a partir dos screenshots (agy/Gemini)...")
            result = engine.generate(prompt, timeout=SUGGEST_TIMEOUT)
            if result.success and result.output.strip():
                title, summary = parse_title_summary(result.output)
            else:
                logger.warning(
                    "suggest_title_and_summary: motor de visão (antigravity) não teve "
                    "sucesso ou devolveu saída vazia (success=%s).", result.success,
                )
        except Exception:  # noqa: BLE001 — falha na visão não deve travar o encerramento
            logger.exception("suggest_title_and_summary: falha no motor de visão (antigravity)")

    # Completa o que faltou (ou tenta do zero, se não havia screenshots) com
    # o motor de texto padrão — só quando algum campo ainda está vazio.
    if not title or not summary:
        try:
            engine = build_engine()
            prompt = (
                "Com base no histórico de janelas ativas abaixo, produza:\n"
                "1) um TÍTULO curto (máximo 10 palavras) para a tarefa;\n"
                "2) um RESUMO em até 3 frases curtas, em pt-BR, de forma IMPESSOAL, "
                "no estilo 'Foi feito X. Foi implementado Y. Foi encaminhado Z.'\n\n"
                "Responda EXATAMENTE neste formato (nada antes nem depois):\n"
                "TÍTULO: <título curto>\n"
                "RESUMO: <resumo>\n\n"
                + (activity or "(sem registro de atividades)")
            )
            result = engine.generate(prompt, timeout=SUGGEST_TIMEOUT)
            if result.success and result.output.strip():
                fb_title, fb_summary = parse_title_summary(result.output)
                title = title or fb_title
                summary = summary or fb_summary
            else:
                logger.warning(
                    "suggest_title_and_summary: motor de texto não teve sucesso ou "
                    "devolveu saída vazia (success=%s).", result.success,
                )
        except Exception:  # noqa: BLE001 — motor indisponível não deve travar o encerramento
            logger.exception("suggest_title_and_summary: falha no motor de texto")

    return title, summary
