"""Cliente Microsoft Graph (Teams) usado pelo `iaw teams`.

Fala direto com a Microsoft Graph API (sem MCP intermediário), autenticando
o usuário via **device code flow** (MSAL) — o mesmo fluxo usado por CLIs que
não podem guardar um client secret. O token é colocado em cache localmente
para não pedir login a cada comando.

Pré-requisito (fora do código, feito uma vez no Azure AD):
um **App Registration** público (sem secret) com "Allow public client
flows" habilitado e as permissões delegadas ``Calendars.ReadWrite``,
``OnlineMeetings.ReadWrite`` e ``User.Read``. O ``client_id`` (e o
``tenant_id``, se for tenant específico) vai em ``iaw config set
teams_client_id/teams_tenant_id``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from . import config_manager as cfg

GRAPH_BASE = "https://graph.microsoft.com/v1.0"
SCOPES = ["Calendars.ReadWrite", "OnlineMeetings.ReadWrite", "User.Read"]


class TeamsError(RuntimeError):
    """Erro de integração com o Microsoft Graph/Teams."""


class TeamsClient:
    def __init__(self, client_id: str | None = None, tenant_id: str | None = None) -> None:
        config = cfg.load_config()
        self.client_id = client_id or config.get("teams_client_id") or ""
        self.tenant_id = tenant_id or config.get("teams_tenant_id") or "organizations"
        self.timezone = config.get("teams_timezone") or "America/Sao_Paulo"
        if not self.client_id:
            raise TeamsError(
                "Client ID do Teams não configurado. Crie um App Registration no "
                "Azure AD (público, com as permissões delegadas Calendars.ReadWrite, "
                "OnlineMeetings.ReadWrite e User.Read) e rode "
                "`iaw config set teams_client_id <app-id>`."
            )
        self._cache: Any = None
        self._pending_flow: dict[str, Any] | None = None

    @property
    def _cache_path(self):
        return cfg.CONFIG_DIR / "teams_token_cache.json"

    def _msal_app(self) -> Any:
        try:
            import msal
        except ImportError as exc:
            raise TeamsError(
                "Dependência 'msal' não instalada. Rode `pip install ia_workflow[teams]`."
            ) from exc

        cache = msal.SerializableTokenCache()
        if self._cache_path.exists():
            cache.deserialize(self._cache_path.read_text(encoding="utf-8"))
        self._cache = cache
        return msal.PublicClientApplication(
            self.client_id,
            authority=f"https://login.microsoftonline.com/{self.tenant_id}",
            token_cache=cache,
        )

    def _save_cache(self) -> None:
        if self._cache is not None and self._cache.has_state_changed:
            cfg.ensure_config_dir()
            self._cache_path.write_text(self._cache.serialize(), encoding="utf-8")

    def _acquire_token(self) -> str:
        app = self._msal_app()
        accounts = app.get_accounts()
        result = None
        if accounts:
            result = app.acquire_token_silent(SCOPES, account=accounts[0])
        if not result:
            flow = app.initiate_device_flow(scopes=SCOPES)
            if "user_code" not in flow:
                raise TeamsError(
                    f"Falha ao iniciar o login: {flow.get('error_description', flow)}"
                )
            print(flow["message"])
            result = app.acquire_token_by_device_flow(flow)
        self._save_cache()
        if not result or "access_token" not in result:
            erro = (result or {}).get("error_description", result)
            raise TeamsError(f"Falha na autenticação Microsoft: {erro}")
        return result["access_token"]

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._acquire_token()}",
            "Content-Type": "application/json",
        }

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            import requests
        except ImportError as exc:
            raise TeamsError(
                "Dependência 'requests' não instalada. Rode `pip install ia_workflow[teams]`."
            ) from exc

        resp = requests.request(
            method, f"{GRAPH_BASE}{path}", headers=self._headers(), timeout=20, **kwargs
        )
        if resp.status_code >= 400:
            raise TeamsError(f"Graph API retornou {resp.status_code}: {resp.text}")
        return resp.json() if resp.content else {}

    def login(self) -> str:
        """Força o login (device code, se necessário) e retorna o nome do usuário."""
        me = self._request("GET", "/me")
        return me.get("displayName", "") or me.get("userPrincipalName", "")

    def is_authenticated(self) -> bool:
        """Verifica (sem interação) se já existe um token válido em cache."""
        app = self._msal_app()
        accounts = app.get_accounts()
        if not accounts:
            return False
        result = app.acquire_token_silent(SCOPES, account=accounts[0])
        return bool(result and "access_token" in result)

    def start_device_login(self) -> dict[str, Any]:
        """Inicia o device code flow sem bloquear, para uso não-interativo (GUI).

        Retorna o código/URL que o usuário deve abrir. Se já houver um token
        em cache válido, retorna ``{"already_authenticated": True}`` direto.
        Complete com :meth:`complete_device_login` (chamada bloqueante — rode
        em thread separada).
        """
        app = self._msal_app()
        accounts = app.get_accounts()
        if accounts:
            result = app.acquire_token_silent(SCOPES, account=accounts[0])
            if result and "access_token" in result:
                self._save_cache()
                return {"already_authenticated": True}

        flow = app.initiate_device_flow(scopes=SCOPES)
        if "user_code" not in flow:
            raise TeamsError(
                f"Falha ao iniciar o login: {flow.get('error_description', flow)}"
            )
        self._pending_flow = flow
        return {
            "already_authenticated": False,
            "user_code": flow["user_code"],
            "verification_uri": flow.get("verification_uri", "https://microsoft.com/devicelogin"),
            "message": flow.get("message", ""),
            "expires_in": flow.get("expires_in", 900),
        }

    def complete_device_login(self) -> str:
        """Bloqueia até o usuário concluir o login iniciado por ``start_device_login``.

        Deve ser chamado a partir da mesma instância (mesmo ``_pending_flow``),
        em uma thread separada da requisição HTTP que iniciou o fluxo.
        """
        if self._pending_flow is None:
            raise TeamsError("Nenhum login pendente. Chame start_device_login primeiro.")
        app = self._msal_app()
        result = app.acquire_token_by_device_flow(self._pending_flow)
        self._pending_flow = None
        self._save_cache()
        if not result or "access_token" not in result:
            erro = (result or {}).get("error_description", result)
            raise TeamsError(f"Falha na autenticação Microsoft: {erro}")
        return self.login()

    def list_meetings(self, start: datetime, end: datetime) -> list[dict[str, Any]]:
        """Lista os eventos da agenda (``/me/calendarView``) entre ``start`` e ``end``."""
        params = {
            "startDateTime": start.isoformat(),
            "endDateTime": end.isoformat(),
            "$orderby": "start/dateTime",
            "$select": "subject,start,end,isOnlineMeeting,onlineMeeting,webLink,attendees",
        }
        data = self._request("GET", "/me/calendarView", params=params)
        return data.get("value", [])

    def create_meeting(
        self,
        *,
        subject: str,
        start: datetime,
        end: datetime,
        attendees: list[str],
        body: str = "",
    ) -> dict[str, Any]:
        """Cria um evento com reunião do Teams, notificando os participantes por e-mail."""
        payload: dict[str, Any] = {
            "subject": subject,
            "start": {"dateTime": start.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": self.timezone},
            "end": {"dateTime": end.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": self.timezone},
            "isOnlineMeeting": True,
            "onlineMeetingProvider": "teamsForBusiness",
            "attendees": [
                {"emailAddress": {"address": email}, "type": "required"} for email in attendees
            ],
        }
        if body:
            payload["body"] = {"contentType": "text", "content": body}
        return self._request("POST", "/me/events", json=payload)
