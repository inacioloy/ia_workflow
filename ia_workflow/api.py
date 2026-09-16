"""API REST para a interface gráfica do IA Workflow.

Servida via FastAPI, expõe os mesmos recursos da CLI como endpoints HTTP.
Iniciar com ``iaw gui`` ou ``python -m ia_workflow.api``.
"""

from __future__ import annotations

import asyncio
import logging
import re
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai_summary
from . import config_manager as cfg
from . import project
from . import recorder
from . import skills as skills_mod
from . import teams_client
from . import work_items
from .gitlab_client import GitLabClient, GitLabError

# Sem isso, avisos/erros de módulos como ai_summary (motor de IA indisponível,
# resposta fora do formato, etc.) não aparecem em lugar nenhum — nem no
# terminal onde `iaw gui` está rodando. `force=False` (padrão) não sobrescreve
# uma config de logging que já exista.
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

app = FastAPI(title="IA Workflow GUI", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _no_cache_static(request: Request, call_next):
    """Evita cache do frontend (HTML/CSS/JS) — a GUI é atualizada com
    frequência durante o desenvolvimento e um asset em cache faz parecer que
    uma correção "não fez nada" quando na verdade o navegador/webview só
    carregou a versão antiga."""
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, must-revalidate"
    return response

# ---------------------------------------------------------------------------
# Diretórios de arquivos estáticos e templates
# ---------------------------------------------------------------------------
GUI_DIR = Path(__file__).parent / "gui"
STATIC_DIR = GUI_DIR / "static"
TEMPLATES_DIR = GUI_DIR / "templates"
DOCS_DIR = Path(__file__).parent.parent / "docs"

if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ---------------------------------------------------------------------------
# Modelos Pydantic
# ---------------------------------------------------------------------------
class ConfigUpdate(BaseModel):
    key: str
    value: Any


class TaskCreate(BaseModel):
    title: str
    kind: str = "task"
    demanda: bool = False
    project_id: str | None = None
    recording: bool = False
    shot_interval: float = 30.0
    monitor: int = 0


class TaskFinish(BaseModel):
    title: str | None = None
    summary: str | None = None
    attach_screenshots: bool = False
    max_attachments: int = 5


class EvidenceFinish(BaseModel):
    summary: str | None = None
    attach_screenshots: bool = True
    max_attachments: int = 5


class EvidenceStart(BaseModel):
    iid: int
    project_id: str | None = None
    shot_interval: float = 30.0
    monitor: int = 0


class TeamsMeetingCreate(BaseModel):
    subject: str
    date: str  # AAAA-MM-DD
    time: str  # HH:MM
    duration: int = 30
    attendees: list[str] = []
    message: str = ""


class SkillUpdateRequest(BaseModel):
    source: str | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _serialize_item(item: Any) -> dict[str, Any]:
    """Converte um objeto python-gitlab num dict serializável."""
    return {
        "iid": getattr(item, "iid", None),
        "title": getattr(item, "title", ""),
        "state": getattr(item, "state", ""),
        "labels": list(getattr(item, "labels", None) or []),
        "web_url": getattr(item, "web_url", ""),
        "issue_type": getattr(item, "issue_type", ""),
        "created_at": getattr(item, "created_at", ""),
        "closed_at": getattr(item, "closed_at", ""),
        "description": getattr(item, "description", "") or "",
    }


# ---------------------------------------------------------------------------
# Página principal
# ---------------------------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
async def index():
    """Serve a página principal da GUI."""
    html_path = TEMPLATES_DIR / "index.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="index.html não encontrado.")
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Configuração
# ---------------------------------------------------------------------------
_SECRET_CONFIG_KEYS = {"gitlab_token"}


@app.get("/api/config")
async def get_config():
    """Retorna a configuração global atual.

    Chaves sensíveis (ex: ``gitlab_token``) nunca são devolvidas em texto puro —
    o servidor roda em HTTP local sem autenticação, então qualquer processo na
    máquina poderia lê-las. O frontend só precisa saber se já há um valor
    salvo (``*_set``) para decidir o que mostrar no campo.
    """
    config = dict(cfg.load_config())
    for key in _SECRET_CONFIG_KEYS:
        has_value = bool(config.get(key))
        config[key] = ""
        config[f"{key}_set"] = has_value
    return config


@app.put("/api/config")
async def update_config(update: ConfigUpdate):
    """Atualiza uma chave da configuração global."""
    if update.key not in cfg.DEFAULT_CONFIG:
        raise HTTPException(status_code=400, detail=f"Chave desconhecida: {update.key}")
    cfg.set(update.key, update.value)
    return {"ok": True, "key": update.key, "value": update.value}


@app.get("/api/config/defaults")
async def get_config_defaults():
    """Retorna os valores padrão da configuração."""
    return cfg.DEFAULT_CONFIG


# ---------------------------------------------------------------------------
# Tasks / Issues
# ---------------------------------------------------------------------------
@app.get("/api/tasks")
async def list_tasks(
    label: str | None = Query(None, description="Label do mês (ex: SET/2026)"),
    include_open: bool = Query(True),
    project_id: str | None = Query(None),
):
    """Lista os work items do mês indicado."""
    month_label = label or work_items.current_month_label()
    try:
        result = work_items.list_month_work_items(
            label=month_label,
            project_id=project_id or None,
            include_open=include_open,
        )
    except GitLabError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    items = []
    for item, categoria, papel, status in result["items"]:
        data = _serialize_item(item)
        data["categoria"] = categoria
        data["papel"] = papel
        data["status"] = status
        items.append(data)

    return {
        "items": items,
        "username": result["username"],
        "label": month_label,
    }


@app.get("/api/relatorio/tasks")
async def relatorio_tasks(
    label: str | None = Query(None, description="Mês do relatório (ex: SET/2026)"),
    project_id: str | None = Query(None),
    incluir_abertos: bool = Query(False),
):
    """Relatório mensal (fechados por categoria + abertos), igual ao `iaw relatorio tasks`."""
    month_label = (label or work_items.current_month_label()).strip().upper()
    try:
        resultado = work_items.list_month_work_items(
            label=month_label, project_id=project_id, include_open=incluir_abertos
        )
    except GitLabError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    grouped = work_items.group_month_items(resultado["items"])

    def _serialize_list(lista):
        out = []
        for item, categoria, papel, status in lista:
            data = _serialize_item(item)
            data["categoria"] = categoria
            data["papel"] = papel
            data["status"] = status
            out.append(data)
        return out

    fechados = {cat: _serialize_list(lista) for cat, lista in grouped["fechados"].items()}
    abertos = _serialize_list(grouped["abertos"]) if incluir_abertos else []
    total = sum(len(v) for v in fechados.values()) + len(abertos)

    return {
        "label": month_label,
        "username": resultado["username"],
        "fechados": fechados,
        "abertos": abertos,
        "total": total,
        "pgd_text": work_items.build_pgd_text(
            grouped["fechados"], grouped["abertos"], include_open=incluir_abertos
        ),
    }


@app.post("/api/tasks")
async def create_task(body: TaskCreate):
    """Cria um work item (Task ou Issue) no GitLab."""
    try:
        item = work_items.create_work_item(
            title=body.title,
            kind=body.kind,
            demanda=body.demanda,
            project_id=body.project_id or None,
        )
    except (ValueError, GitLabError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    result = _serialize_item(item)

    # Inicia a gravação se solicitado.
    if body.recording:
        config = cfg.load_config()
        project_id = body.project_id or config.get("gitlab_project", "")
        try:
            session = recorder.start_recording(
                iid=item.iid,
                project_id=project_id,
                title=body.title,
                shot_interval=body.shot_interval,
                monitor=body.monitor,
                mode="task",
            )
            result["recording"] = True
            result["session"] = {
                "started_at": session["started_at"],
                "shot_interval": session["shot_interval"],
            }
        except RuntimeError as exc:
            result["recording"] = False
            result["recording_error"] = str(exc)

    return result


@app.post("/api/tasks/{iid}/finish")
async def finish_task(iid: int, body: TaskFinish):
    """Finaliza uma task: para gravação, atualiza e fecha o work item."""
    session = recorder.load_session()

    config = cfg.load_config()
    project_id = ""

    if session and session.get("iid") == iid:
        project_id = session["project_id"]
        activity = recorder.stop_recording(session)

        title, summary = body.title, body.summary
        if not (title or "").strip() and not (summary or "").strip():
            shots_for_summary = recorder.list_screenshots(session)
            title, summary = await asyncio.to_thread(
                ai_summary.suggest_title_and_summary, activity, shots_for_summary
            )

        attachments: list[str] = []
        if body.attach_screenshots:
            attachments = recorder.list_screenshots(
                session, max_shots=body.max_attachments
            )

        try:
            item = work_items.finish_work_item(
                project_id=project_id,
                iid=iid,
                title=title or None,
                description=summary or None,
                attachments=attachments or None,
                close=True,
            )
        except GitLabError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        recorder.clear_session(session)
        return _serialize_item(item)

    # Sem gravação ativa — finaliza diretamente pelo GitLab.
    project_id = config.get("gitlab_project", "")
    if not project_id:
        raise HTTPException(
            status_code=400, detail="Projeto GitLab não configurado."
        )
    try:
        item = work_items.finish_work_item(
            project_id=project_id,
            iid=iid,
            title=body.title,
            description=body.summary,
            close=True,
        )
    except GitLabError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return _serialize_item(item)


# ---------------------------------------------------------------------------
# Evidências
# ---------------------------------------------------------------------------
@app.post("/api/evidence/start")
async def start_evidence(body: EvidenceStart):
    """Inicia a gravação de evidências para uma Issue/Task já existente."""
    config = cfg.load_config()
    project_id = body.project_id or config.get("gitlab_project", "")
    if not project_id:
        raise HTTPException(status_code=400, detail="Projeto GitLab não configurado.")

    client = GitLabClient()
    try:
        item = client.get_issue(project_id, body.iid)
    except GitLabError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    try:
        session = recorder.start_recording(
            iid=body.iid,
            project_id=project_id,
            title=getattr(item, "title", "") or "",
            shot_interval=body.shot_interval,
            monitor=body.monitor,
            mode="evidence",
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {
        "ok": True,
        "iid": body.iid,
        "title": getattr(item, "title", ""),
        "web_url": getattr(item, "web_url", ""),
        "started_at": session["started_at"],
    }


@app.post("/api/evidence/{iid}/finish")
async def finish_evidence(iid: int, body: EvidenceFinish):
    """Finaliza evidências: posta comentário na Issue/Task."""
    session = recorder.load_session()
    if not session or session.get("iid") != iid:
        raise HTTPException(
            status_code=400, detail="Nenhuma gravação ativa para este item."
        )

    activity = recorder.stop_recording(session)

    summary = body.summary
    if not (summary or "").strip():
        shots_for_summary = recorder.list_screenshots(session)
        _, summary = await asyncio.to_thread(
            ai_summary.suggest_title_and_summary, activity, shots_for_summary
        )

    attachments: list[str] = []
    if body.attach_screenshots:
        attachments = recorder.list_screenshots(
            session, max_shots=body.max_attachments
        )

    project_id = session["project_id"]
    try:
        work_items.add_evidence(
            project_id=project_id,
            iid=iid,
            summary=summary,
            attachments=attachments or None,
        )
        item = GitLabClient().get_issue(project_id, iid)
    except GitLabError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    recorder.clear_session(session)
    return {"ok": True, "iid": iid, "web_url": getattr(item, "web_url", "")}


# ---------------------------------------------------------------------------
# Gravação (Recording)
# ---------------------------------------------------------------------------
@app.get("/api/recording/status")
async def recording_status():
    """Retorna o status da gravação ativa ou null."""
    session = recorder.load_session()
    if session is None:
        return None
    shot_count = len(recorder.list_screenshots(session, max_shots=9999))
    return {
        "iid": session.get("iid"),
        "title": session.get("title", ""),
        "project_id": session.get("project_id", ""),
        "started_at": session.get("started_at", ""),
        "shot_interval": session.get("shot_interval", 30),
        "monitor": session.get("monitor", 0),
        "mode": session.get("mode", "task"),
        "screenshot_count": shot_count,
    }


@app.post("/api/recording/cancel")
async def cancel_recording():
    """Cancela a gravação ativa sem enviar nada ao GitLab (descarta screenshots).

    Usado quando o finish trava/dá erro e o usuário só quer destravar.
    """
    session = recorder.load_session()
    if session is None:
        raise HTTPException(status_code=404, detail="Nenhuma gravação ativa.")
    recorder.cancel_recording(session)
    return {"ok": True}


@app.get("/api/recording/suggest")
async def suggest_recording_summary():
    """Sugere (melhor esforço, por IA) título e resumo a partir da gravação
    ativa — sem pará-la. Usado pelo botão "Sugerir com IA" no modal de
    finalizar; pode demorar (chama o motor de IA), então roda em thread
    separada para não travar o servidor local."""
    session = recorder.load_session()
    if session is None:
        raise HTTPException(status_code=404, detail="Nenhuma gravação ativa.")

    activity = recorder.read_activity_log(session)
    shots = recorder.list_screenshots(session)
    title, summary = await asyncio.to_thread(
        ai_summary.suggest_title_and_summary, activity, shots
    )
    return {"title": title, "summary": summary}


@app.get("/api/recording/screenshots")
async def recording_screenshots():
    """Lista os screenshots da gravação ativa."""
    session = recorder.load_session()
    if session is None:
        return []
    shots = recorder.list_screenshots(session, max_shots=9999)
    return [Path(s).name for s in shots]


@app.get("/api/recording/screenshot/{filename}")
async def get_screenshot(filename: str):
    """Serve um screenshot específico da gravação ativa."""
    session = recorder.load_session()
    if session is None:
        raise HTTPException(status_code=404, detail="Nenhuma gravação ativa.")
    shots_dir = Path(session.get("shots_dir", ""))
    file_path = shots_dir / filename
    if not file_path.is_file() or not file_path.is_relative_to(shots_dir):
        raise HTTPException(status_code=404, detail="Screenshot não encontrado.")
    return FileResponse(str(file_path))


# ---------------------------------------------------------------------------
# WebSocket — status da gravação em tempo real
# ---------------------------------------------------------------------------
@app.websocket("/ws/recording")
async def ws_recording(websocket: WebSocket):
    """Envia atualizações periódicas do status da gravação via WebSocket."""
    await websocket.accept()
    try:
        while True:
            session = recorder.load_session()
            if session:
                shot_count = len(recorder.list_screenshots(session, max_shots=9999))
                await websocket.send_json({
                    "active": True,
                    "iid": session.get("iid"),
                    "title": session.get("title", ""),
                    "started_at": session.get("started_at", ""),
                    "shot_interval": session.get("shot_interval", 30),
                    "mode": session.get("mode", "task"),
                    "screenshot_count": shot_count,
                })
            else:
                await websocket.send_json({"active": False})
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        pass


# ---------------------------------------------------------------------------
# Microsoft Teams
# ---------------------------------------------------------------------------
# O device code flow do MSAL é bloqueante (fica esperando o usuário confirmar
# o código numa outra aba/dispositivo), então roda em thread própria; o estado
# é guardado aqui e consultado por polling a partir do frontend.
_teams_login_lock = threading.Lock()
_teams_login_state: dict[str, Any] = {"status": "idle"}  # idle | pending | success | error


@app.get("/api/teams/status")
async def teams_status():
    """Retorna se o Teams está configurado e autenticado."""
    config = cfg.load_config()
    if not config.get("teams_client_id"):
        return {"configured": False, "authenticated": False}
    try:
        client = teams_client.TeamsClient()
        authenticated = client.is_authenticated()
    except teams_client.TeamsError:
        return {"configured": False, "authenticated": False}
    return {"configured": True, "authenticated": authenticated}


def _run_device_login(client: "teams_client.TeamsClient") -> None:
    try:
        name = client.complete_device_login()
        with _teams_login_lock:
            _teams_login_state.update(status="success", name=name)
    except teams_client.TeamsError as exc:
        with _teams_login_lock:
            _teams_login_state.update(status="error", error=str(exc))


@app.post("/api/teams/login/start")
async def teams_login_start():
    """Inicia o device code flow e retorna o código para o usuário confirmar."""
    try:
        client = teams_client.TeamsClient()
        flow_info = client.start_device_login()
    except teams_client.TeamsError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if flow_info.get("already_authenticated"):
        with _teams_login_lock:
            _teams_login_state.clear()
            _teams_login_state.update(status="success", name="")
        return {"already_authenticated": True}

    with _teams_login_lock:
        _teams_login_state.clear()
        _teams_login_state.update(status="pending")

    thread = threading.Thread(target=_run_device_login, args=(client,), daemon=True)
    thread.start()

    return {
        "already_authenticated": False,
        "user_code": flow_info["user_code"],
        "verification_uri": flow_info["verification_uri"],
        "message": flow_info["message"],
        "expires_in": flow_info["expires_in"],
    }


@app.get("/api/teams/login/status")
async def teams_login_status():
    """Consultado por polling pelo frontend enquanto o login está pendente."""
    with _teams_login_lock:
        return dict(_teams_login_state)


@app.get("/api/teams/meetings")
async def teams_meetings(days: int = Query(7, ge=1, le=60)):
    """Lista as reuniões da agenda nos próximos N dias."""
    try:
        client = teams_client.TeamsClient()
        now = datetime.now()
        events = client.list_meetings(now, now + timedelta(days=days))
    except teams_client.TeamsError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    result = []
    for ev in events:
        result.append({
            "subject": ev.get("subject", ""),
            "start": (ev.get("start") or {}).get("dateTime", ""),
            "end": (ev.get("end") or {}).get("dateTime", ""),
            "attendees": [
                (a.get("emailAddress") or {}).get("name")
                or (a.get("emailAddress") or {}).get("address", "")
                for a in (ev.get("attendees") or [])
            ],
            "join_url": ((ev.get("onlineMeeting") or {}).get("joinUrl")) or ev.get("webLink", ""),
        })
    return result


@app.post("/api/teams/meetings")
async def create_teams_meeting(body: TeamsMeetingCreate):
    """Agenda uma reunião do Teams e notifica os participantes."""
    try:
        start_dt = datetime.strptime(f"{body.date} {body.time}", "%Y-%m-%d %H:%M")
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail="Data/hora inválidas (use AAAA-MM-DD e HH:MM)."
        ) from exc
    end_dt = start_dt + timedelta(minutes=body.duration)

    try:
        client = teams_client.TeamsClient()
        event = client.create_meeting(
            subject=body.subject,
            start=start_dt,
            end=end_dt,
            attendees=body.attendees,
            body=body.message,
        )
    except teams_client.TeamsError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "subject": body.subject,
        "start": start_dt.isoformat(),
        "join_url": (event.get("onlineMeeting") or {}).get("joinUrl") or event.get("webLink", ""),
    }


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------
# Como .iaw/ é por projeto, estes endpoints operam no diretório em que o
# `iaw gui` foi iniciado — mesma convenção do `iaw skill` na CLI.
def _serialize_skill(s: "skills_mod.SkillInfo") -> dict[str, Any]:
    return {
        "name": s.name,
        "description": s.description,
        "enabled": s.enabled,
        "baseline": s.baseline,
        "has_evals": s.has_evals,
    }


@app.get("/api/skills")
async def list_skills():
    """Lista as skills do projeto atual (.iaw/skills/), com estado e score."""
    return [_serialize_skill(s) for s in skills_mod.list_skills(project.IAW_DIR)]


@app.post("/api/skills/{name}/enable")
async def enable_skill(name: str):
    skills_mod.set_enabled(project.IAW_DIR, name, True)
    return {"ok": True, "name": name, "enabled": True}


@app.post("/api/skills/{name}/disable")
async def disable_skill(name: str):
    skills_mod.set_enabled(project.IAW_DIR, name, False)
    return {"ok": True, "name": name, "enabled": False}


@app.get("/api/skills/{name}/history")
async def skill_history(name: str):
    """Histórico de atualizações (aplicadas/bloqueadas), mais recente por último."""
    return skills_mod.load_history(project.IAW_DIR, name)


@app.post("/api/skills/{name}/update")
async def update_skill(name: str, body: SkillUpdateRequest):
    """Atualiza uma skill a partir da fonte central, com trava de qualidade
    (só aplica se o score do eval da nova versão for >= ao baseline atual).

    Pode chamar o motor de IA (evals) e demorar — roda em thread separada
    para não travar o servidor local enquanto espera.
    """
    try:
        result = await asyncio.to_thread(skills_mod.update_skill_gated, name, source=body.source)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result


# ---------------------------------------------------------------------------
# Documentação (Ajuda)
# ---------------------------------------------------------------------------
def _doc_title(path: Path) -> str:
    """Extrai o título de um documento markdown (primeiro heading #)."""
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("# "):
                return stripped.lstrip("# ").strip()
    except OSError:
        pass
    return path.stem.replace("_", " ").title()


# Categorias por documento, para o filtro da aba Ajuda — mantido aqui (não
# como frontmatter nos .md) porque os docs também são lidos fora da GUI
# (README, GitHub). "Configuração" = artigo explica como configurar algo;
# "Ferramentas" = explica como usar uma ferramenta do dia a dia (task
# manager, reuniões, relatórios...); "Conceitos" = arquitetura/fundamentos.
DOC_CATEGORIES: dict[str, list[str]] = {
    "GUI.md": ["Ferramentas", "Configuração"],
    "GESTAO_TAREFAS_GITLAB.md": ["Ferramentas"],
    "EVALS.md": ["Ferramentas"],
    "GUIA_DESENVOLVEDOR.md": ["Conceitos", "Configuração"],
    "WORKFLOWS.md": ["Conceitos"],
    "exemplos_fluxos_dev.md": ["Conceitos", "Ferramentas"],
    "PLANO.md": ["Conceitos"],
    "MIGRACAO_SUAP.md": ["Conceitos"],
    "SPEC_DRIVEN_DEVELOPMENT.md": ["Conceitos"],
}


@app.get("/api/docs")
async def list_docs():
    """Lista todos os documentos disponíveis na pasta docs/."""
    if not DOCS_DIR.is_dir():
        return []
    docs = sorted(DOCS_DIR.glob("*.md"), key=lambda p: p.name)
    return [
        {
            "filename": p.name,
            "title": _doc_title(p),
            "size": p.stat().st_size,
            "categories": DOC_CATEGORIES.get(p.name, ["Conceitos"]),
        }
        for p in docs
    ]


@app.get("/api/docs/search")
async def search_docs(q: str = Query(..., min_length=1, description="Termo de busca")):
    """Pesquisa em todos os documentos por um termo (case-insensitive)."""
    if not DOCS_DIR.is_dir():
        return {"query": q, "results": []}

    query_lower = q.lower()
    results: list[dict[str, Any]] = []
    total_matches = 0
    max_per_file = 5
    max_total = 50

    for doc_path in sorted(DOCS_DIR.glob("*.md"), key=lambda p: p.name):
        try:
            content = doc_path.read_text(encoding="utf-8")
        except OSError:
            continue

        lines = content.splitlines()
        current_heading = ""
        file_matches: list[dict[str, Any]] = []

        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("#"):
                current_heading = stripped.lstrip("#").strip()

            if query_lower in line.lower() and len(file_matches) < max_per_file:
                # Extrai ~80 caracteres de contexto ao redor do match.
                idx = line.lower().find(query_lower)
                start = max(0, idx - 40)
                end = min(len(line), idx + len(q) + 40)
                snippet = line[start:end].strip()
                if start > 0:
                    snippet = "..." + snippet
                if end < len(line):
                    snippet = snippet + "..."

                # Destaca o termo encontrado com <mark>.
                snippet = re.sub(
                    re.escape(q),
                    lambda m: f"<mark>{m.group()}</mark>",
                    snippet,
                    flags=re.IGNORECASE,
                )

                file_matches.append({
                    "line_number": i + 1,
                    "snippet": snippet,
                    "heading": current_heading,
                })
                total_matches += 1
                if total_matches >= max_total:
                    break

        if file_matches:
            results.append({
                "filename": doc_path.name,
                "title": _doc_title(doc_path),
                "matches": file_matches,
            })

        if total_matches >= max_total:
            break

    return {"query": q, "results": results}


@app.get("/api/docs/{filename}")
async def get_doc(filename: str):
    """Retorna o conteúdo completo de um documento markdown."""
    doc_path = DOCS_DIR / filename
    if not doc_path.is_file() or not doc_path.suffix == ".md":
        raise HTTPException(status_code=404, detail="Documento não encontrado.")
    if not doc_path.is_relative_to(DOCS_DIR):
        raise HTTPException(status_code=403, detail="Acesso negado.")
    content = doc_path.read_text(encoding="utf-8")
    return {
        "filename": filename,
        "title": _doc_title(doc_path),
        "content": content,
    }


# ---------------------------------------------------------------------------
# Entrypoint direto
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8420)
