"""Gerenciador de Skills do iaw.

As skills vivem em `.iaw/skills/<nome>/SKILL.md` (formato canônico, com
frontmatter YAML). Este módulo lista, adiciona e atualiza skills a partir de
um repositório central (local ou Git), controla se cada skill está
habilitada (usada pelo runner) e guarda o histórico de versões aplicadas
(autor + score de qualidade), com uma trava de qualidade: uma atualização só
é aplicada se passar nos evals da skill (``.iaw/evals/<nome>/``) com score
>= ao baseline atual.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from . import config_manager as cfg
from . import project

STATE_FILE = "skills_state.json"
HISTORY_FILE = "skills_history.json"


@dataclass
class SkillInfo:
    name: str
    description: str
    path: Path
    enabled: bool = True
    baseline: float | None = None
    has_evals: bool = False


def parse_frontmatter(text: str) -> dict:
    """Extrai o frontmatter YAML de um SKILL.md (se houver)."""
    if not text.lstrip().startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    try:
        data = yaml.safe_load(parts[1])
    except yaml.YAMLError:
        return {}
    return data if isinstance(data, dict) else {}


def _flatten(value: str | None) -> str:
    """Achata a descrição (que pode ser multi-linha) para exibição."""
    if not value:
        return ""
    return " ".join(value.split())


def list_skills(iaw_dir: Path) -> list[SkillInfo]:
    """Lista as skills presentes em `.iaw/skills/`."""
    skills_dir = iaw_dir / "skills"
    if not skills_dir.is_dir():
        return []

    # Import tardio: evals.py importa skills.py (parse_frontmatter), então um
    # import no topo deste módulo criaria um ciclo.
    from . import evals as evals_mod

    skills_with_evals = set(evals_mod.skills_with_evals(iaw_dir))

    result: list[SkillInfo] = []
    for skill_dir in sorted(skills_dir.iterdir()):
        skill_file = skill_dir / "SKILL.md"
        if skill_dir.is_dir() and skill_file.is_file():
            fm = parse_frontmatter(skill_file.read_text(encoding="utf-8"))
            name = fm.get("name", skill_dir.name)
            result.append(
                SkillInfo(
                    name=name,
                    description=_flatten(fm.get("description")),
                    path=skill_dir,
                    enabled=is_enabled(iaw_dir, name),
                    baseline=evals_mod.load_baseline(iaw_dir, name),
                    has_evals=name in skills_with_evals,
                )
            )
    return result


# --------------------------------------------------------------------------- #
# Estado (habilitar/desabilitar) — .iaw/skills_state.json
# --------------------------------------------------------------------------- #
def _state_path(iaw_dir: Path) -> Path:
    return iaw_dir / STATE_FILE


def load_state(iaw_dir: Path) -> dict[str, Any]:
    path = _state_path(iaw_dir)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def save_state(iaw_dir: Path, state: dict[str, Any]) -> None:
    iaw_dir.mkdir(parents=True, exist_ok=True)
    _state_path(iaw_dir).write_text(
        json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def is_enabled(iaw_dir: Path, name: str) -> bool:
    """Skills são habilitadas por padrão — só ficam indisponíveis se
    explicitamente desabilitadas."""
    return bool(load_state(iaw_dir).get(name, {}).get("enabled", True))


def set_enabled(iaw_dir: Path, name: str, enabled: bool) -> None:
    state = load_state(iaw_dir)
    state.setdefault(name, {})["enabled"] = enabled
    save_state(iaw_dir, state)


# --------------------------------------------------------------------------- #
# Histórico de versões — .iaw/skills_history.json
# --------------------------------------------------------------------------- #
def _history_path(iaw_dir: Path) -> Path:
    return iaw_dir / HISTORY_FILE


def load_history(iaw_dir: Path, name: str) -> list[dict[str, Any]]:
    """Histórico de atualizações aplicadas/bloqueadas de uma skill, mais recente por último."""
    path = _history_path(iaw_dir)
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    return data.get(name, []) if isinstance(data, dict) else []


def _append_history(iaw_dir: Path, name: str, entry: dict[str, Any]) -> None:
    path = _history_path(iaw_dir)
    data: dict[str, Any] = {}
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            data = {}
    data.setdefault(name, []).append(entry)
    iaw_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _git_last_author(repo_dir: Path, relative_path: Path) -> str:
    """Autor do último commit que tocou ``relative_path`` dentro de ``repo_dir``
    (fonte de skills clonada/copiada). Retorna 'desconhecido' se não for um
    repositório git ou o comando falhar."""
    try:
        result = subprocess.run(
            ["git", "log", "-1", "--format=%an <%ae>", "--", str(relative_path)],
            cwd=repo_dir,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "desconhecido"
    author = (result.stdout or "").strip()
    return author if result.returncode == 0 and author else "desconhecido"


def _fetch_source(source: str, dest: Path) -> None:
    """Copia o repositório/fonte de skills para `dest`.

    Suporta caminho local ou URL Git (clone raso).
    """
    if source.startswith(("http://", "https://", "git@", "ssh://")):
        subprocess.run(
            ["git", "clone", "--depth", "1", source, str(dest)],
            check=True,
            capture_output=True,
            text=True,
        )
    else:
        src = Path(source).expanduser()
        if not src.is_dir():
            raise FileNotFoundError(f"Fonte de skills não encontrada: {src}")
        shutil.copytree(src, dest, dirs_exist_ok=True)


def _find_skill_in_source(source_dir: Path, name: str) -> Path | None:
    """Localiza uma skill pelo nome dentro da fonte (procurando SKILL.md)."""
    for candidate in source_dir.rglob("SKILL.md"):
        fm = parse_frontmatter(candidate.read_text(encoding="utf-8"))
        if fm.get("name") == name or candidate.parent.name == name:
            return candidate.parent
    return None


SKILL_TEMPLATE = """---
name: {name}
description: {description}
trigger: /{name}
---
# Skill: {name}

<!-- Escreva aqui as instruções do especialista: contexto, padrões, guardrails -->
"""


def create_skill(name: str, description: str = "", overwrite: bool = False) -> Path:
    """Cria uma nova skill em branco (``.iaw/skills/<name>/SKILL.md``)."""
    skill_dir = project.IAW_DIR / "skills" / name
    skill_file = skill_dir / "SKILL.md"
    if skill_file.exists() and not overwrite:
        raise FileExistsError(f"Skill '{name}' já existe em {skill_dir}.")
    skill_dir.mkdir(parents=True, exist_ok=True)
    skill_file.write_text(
        SKILL_TEMPLATE.format(
            name=name, description=description or f"Skill {name}."
        ),
        encoding="utf-8",
    )
    return skill_file


def add_skill(name: str, source: str | None = None, overwrite: bool = False) -> Path:
    """Adiciona uma skill ao `.iaw/skills/` a partir da fonte central."""
    source = source or cfg.get("skill_repo", "")
    if not source:
        raise ValueError(
            "Nenhuma fonte de skills configurada. Use `--source <path|url>` ou "
            "`iaw config set skill_repo <path|url>`."
        )

    dest_skill = project.IAW_DIR / "skills" / name
    if dest_skill.exists() and not overwrite:
        raise FileExistsError(f"Skill '{name}' já existe em {dest_skill}.")

    with tempfile.TemporaryDirectory(prefix="iaw-skills-") as tmp:
        tmp_dir = Path(tmp)
        _fetch_source(source, tmp_dir / "src")
        skill_dir = _find_skill_in_source(tmp_dir / "src", name)
        if skill_dir is None:
            raise FileNotFoundError(f"Skill '{name}' não encontrada na fonte '{source}'.")
        if dest_skill.exists() and overwrite:
            shutil.rmtree(dest_skill)
        shutil.copytree(skill_dir, dest_skill)

    return dest_skill


def update_skill_gated(
    name: str,
    *,
    source: str | None = None,
    engine: Any = None,
) -> dict[str, Any]:
    """Atualiza uma skill já instalada a partir da fonte central, com trava de
    qualidade: se a skill tem golden dataset (``.iaw/evals/<name>/``), a nova
    versão só é aplicada se o score do eval for >= ao baseline atual — senão a
    atualização é descartada e a versão local é mantida. Sem golden dataset,
    não há como medir, então aplica direto (e registra isso no histórico).

    Em ambos os casos, grava uma entrada em ``.iaw/skills_history.json`` com
    autor (``git log`` da fonte), score e se foi aplicada.

    Retorna ``{"applied": bool, "score": float|None, "baseline": float|None,
    "author": str, "reason": str|None}``.
    """
    from . import evals as evals_mod  # import tardio: evita ciclo (evals importa skills)

    source = source or cfg.get("skill_repo", "")
    if not source:
        raise ValueError(
            "Nenhuma fonte de skills configurada. Use `--source <path|url>` ou "
            "`iaw config set skill_repo <path|url>`."
        )

    iaw_dir = project.IAW_DIR
    dest_skill = iaw_dir / "skills" / name
    if not dest_skill.is_dir():
        raise FileNotFoundError(
            f"Skill '{name}' não está instalada localmente — use `iaw skill add` primeiro."
        )

    has_evals = bool(evals_mod.load_cases(iaw_dir, name))
    baseline = evals_mod.load_baseline(iaw_dir, name)
    entry: dict[str, Any] = {"date": datetime.now().isoformat(timespec="seconds")}

    with tempfile.TemporaryDirectory(prefix="iaw-skills-") as tmp:
        tmp_dir = Path(tmp)
        src_root = tmp_dir / "src"
        _fetch_source(source, src_root)
        new_skill_dir = _find_skill_in_source(src_root, name)
        if new_skill_dir is None:
            raise FileNotFoundError(f"Skill '{name}' não encontrada na fonte '{source}'.")

        author = _git_last_author(src_root, new_skill_dir.relative_to(src_root))
        entry["author"] = author

        if not has_evals:
            shutil.rmtree(dest_skill)
            shutil.copytree(new_skill_dir, dest_skill)
            entry.update(applied=True, score=None, baseline=baseline)
            reason = "Skill sem golden dataset (.iaw/evals/<skill>/) — aplicada sem medir eficiência."
            _append_history(iaw_dir, name, entry)
            return {"applied": True, "score": None, "baseline": baseline, "author": author, "reason": reason}

        # Testa a NOVA versão antes de confirmar: troca temporariamente o
        # SKILL.md local pelo da fonte, roda o eval, e desfaz se reprovar.
        backup_dir = tmp_dir / "backup"
        shutil.copytree(dest_skill, backup_dir)
        shutil.rmtree(dest_skill)
        shutil.copytree(new_skill_dir, dest_skill)

        report = evals_mod.eval_skill(iaw_dir, name, engine=engine, update_baseline=False)
        new_score = report.score

        if baseline is not None and new_score < baseline:
            shutil.rmtree(dest_skill)
            shutil.copytree(backup_dir, dest_skill)
            entry.update(applied=False, score=new_score, baseline=baseline)
            _append_history(iaw_dir, name, entry)
            reason = (
                f"Score da nova versão ({new_score:.1f}) menor que o baseline atual "
                f"({baseline:.1f}) — atualização bloqueada, versão local mantida."
            )
            return {"applied": False, "score": new_score, "baseline": baseline, "author": author, "reason": reason}

        evals_mod.save_baseline(iaw_dir, name, new_score)
        entry.update(applied=True, score=new_score, baseline=baseline)
        _append_history(iaw_dir, name, entry)
        return {"applied": True, "score": new_score, "baseline": baseline, "author": author, "reason": None}


def update_skills(source: str | None = None) -> list[dict[str, Any]]:
    """Atualiza todas as skills instaladas a partir da fonte central, uma a
    uma, aplicando a trava de qualidade de :func:`update_skill_gated` em cada
    uma. Retorna a lista de resultados (um por skill, na ordem)."""
    source = source or cfg.get("skill_repo", "")
    if not source:
        raise ValueError(
            "Nenhuma fonte de skills configurada. Use `--source <path|url>` ou "
            "`iaw config set skill_repo <path|url>`."
        )

    results: list[dict[str, Any]] = []
    for info in list_skills(project.IAW_DIR):
        try:
            result = update_skill_gated(info.name, source=source)
        except FileNotFoundError as exc:
            result = {"applied": False, "score": None, "baseline": None, "author": "", "reason": str(exc)}
        result["name"] = info.name
        results.append(result)
    return results
