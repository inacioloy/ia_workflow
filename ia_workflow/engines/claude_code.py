"""Motor Claude Code via CLI ``claude`` (modo --print, não interativo).

Usa o CLI oficial (``claude``), que reaproveita o login já configurado na
máquina do desenvolvedor (assinatura Claude ou API key). Executa
``claude --print`` em modo JSON e lê o campo ``result``.

Exige: ``claude`` no PATH (Claude Code). Configure com:

    iaw config set default_engine claude
    iaw config set default_model sonnet   # opcional (aceita alias: opus, sonnet, fable...)
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Optional

from .base import AIEngine, EngineResult


class ClaudeCodeEngine(AIEngine):
    name = "claude"

    def __init__(
        self,
        *,
        skip_permissions: bool | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(**kwargs)
        # None => decide pelo auto_write_files (verdadeiro por padrão).
        self.skip_permissions = skip_permissions

    # Aliases aceitos pelo CLI ``claude --model`` (além de IDs ``claude-*``).
    _ALIASES = {"opus", "sonnet", "haiku", "fable", "default", "opusplan"}

    def _claude_model(self) -> str | None:
        """Devolve o modelo só se for um modelo Claude.

        ``default_model`` é compartilhado entre os motores: um valor de outro
        provedor (ex.: "Gemini 3.1 Pro (High)", do antigravity) faria o CLI
        falhar com ``unrecognized_model``. Nesse caso, usa o padrão do CLI.
        """
        model = (self.model or "").strip()
        if not model:
            return None
        low = model.lower()
        if low in self._ALIASES or low.startswith("claude-") or low.split("[", 1)[0] in self._ALIASES:
            return model
        return None

    def generate(
        self,
        prompt: str,
        *,
        context_files: list[str | Path] | None = None,
        working_dir: str | Path | None = None,
        stream: Optional[Callable[[str], None]] = None,
        timeout: float | None = None,
    ) -> EngineResult:
        if shutil.which("claude") is None:
            return EngineResult(
                success=False,
                error="Comando 'claude' não encontrado no PATH. Instale o Claude Code.",
            )

        cwd = Path(working_dir).resolve() if working_dir else Path.cwd()
        full_prompt = self.build_prompt(prompt, context_files)

        cmd = ["claude", "--print", full_prompt, "--output-format", "json"]
        model = self._claude_model()
        if model:
            cmd += ["--model", model]
        cmd += ["--add-dir", str(cwd)]

        # Sem aprovação de permissões o modo --print (não interativo) não
        # consegue confirmar o uso de ferramentas, travando etapas de código.
        skip = self.skip_permissions
        if skip is None:
            skip = self.auto_write_files
        cmd += ["--permission-mode", "bypassPermissions" if skip else "plan"]

        try:
            result = subprocess.run(
                cmd,
                cwd=str(cwd),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return EngineResult(success=False, error="Timeout ao executar o Claude Code.")

        stdout = (result.stdout or "").strip()
        stderr = (result.stderr or "").strip()

        # O stdout é um objeto JSON (uma linha). Toleramos ruído antes/depois.
        start, end = stdout.find("{"), stdout.rfind("}")
        data: dict = {}
        if start != -1 and end != -1:
            try:
                parsed = json.loads(stdout[start : end + 1])
                if isinstance(parsed, dict):
                    data = parsed
            except json.JSONDecodeError:
                data = {}

        response = str(data.get("result", "")).strip()
        is_error = bool(data.get("is_error", result.returncode != 0))

        if stream and response:
            stream(response)

        if not is_error and (response or result.returncode == 0):
            return EngineResult(success=True, output=response or stdout, error=stderr)

        return EngineResult(
            success=False,
            output=response or stdout,
            error=stderr or f"Claude Code encerrou com código {result.returncode}.",
        )
