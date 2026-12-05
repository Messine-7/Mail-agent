"""Accès à la boîte Outlook personnelle par Microsoft Graph.

Connexion par « device code » : au premier lancement, un code s'affiche, on le
saisit sur https://microsoft.com/devicelogin, puis le jeton (avec son refresh
token) est gardé dans .cache/ et renouvelé sans intervention.
"""

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import msal
import requests

GRAPH = "https://graph.microsoft.com/v1.0"
SCOPES = ["Mail.ReadWrite"]  # MSAL ajoute offline_access, openid et profile

MESSAGE_FIELDS = ",".join(
    [
        "id",
        "internetMessageId",
        "subject",
        "from",
        "receivedDateTime",
        "bodyPreview",
        "importance",
        "flag",
        "internetMessageHeaders",
    ]
)


class Outlook:
    def __init__(self, client_id: str, authority: str, cache_path: Path):
        if not client_id:
            raise SystemExit(
                "MS_CLIENT_ID absent du .env : enregistrer l'application (voir README)."
            )
        self.cache_path = cache_path
        self.cache = msal.SerializableTokenCache()
        if cache_path.exists():
            self.cache.deserialize(cache_path.read_text(encoding="utf-8"))
        self.app = msal.PublicClientApplication(
            client_id, authority=authority, token_cache=self.cache
        )
        self.session = requests.Session()

    # ── Authentification ─────────────────────────────────────────────────────
    def _save_cache(self) -> None:
        if self.cache.has_state_changed:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_text(self.cache.serialize(), encoding="utf-8")

    def _token(self) -> str:
        result = None
        accounts = self.app.get_accounts()
        if accounts:
            result = self.app.acquire_token_silent(SCOPES, account=accounts[0])
        if not result:
            flow = self.app.initiate_device_flow(scopes=SCOPES)
            if "user_code" not in flow:
                raise SystemExit(f"Échec du device code : {flow}")
            print(flow["message"], flush=True)
            result = self.app.acquire_token_by_device_flow(flow)
        self._save_cache()
        if "access_token" not in result:
            raise SystemExit(
                f"Connexion Microsoft refusée : {result.get('error_description', result)}"
            )
        return result["access_token"]

    # ── Appels Graph ─────────────────────────────────────────────────────────
    def _request(self, method: str, url: str, **kwargs) -> dict:
        if not url.startswith("http"):
            url = GRAPH + url
        for attempt in range(5):
            headers = {"Authorization": f"Bearer {self._token()}"}
            resp = self.session.request(method, url, headers=headers, timeout=60, **kwargs)
            if resp.status_code in (429, 503, 504):
                time.sleep(int(resp.headers.get("Retry-After", 2**attempt)))
                continue
            if not resp.ok:
                raise RuntimeError(f"Graph {method} {url} → {resp.status_code} : {resp.text[:300]}")
            return resp.json() if resp.content else {}
        raise RuntimeError(f"Graph {method} {url} : trop de tentatives")

    def me(self) -> str:
        data = self._request("GET", "/me?$select=userPrincipalName,mail")
        return data.get("mail") or data.get("userPrincipalName", "?")

    def folder_id(self, name: str, create: bool = True) -> str | None:
        """Identifiant d'un dossier de premier niveau, créé s'il manque."""
        safe = name.replace("'", "''")
        data = self._request(
            "GET", f"/me/mailFolders?$filter=displayName eq '{safe}'&$select=id"
        )
        if data.get("value"):
            return data["value"][0]["id"]
        if not create:
            return None
        return self._request("POST", "/me/mailFolders", json={"displayName": name})["id"]

    def inbox_messages(self, days: int, limit: int) -> list[dict]:
        """Mails de la boîte de réception reçus depuis `days` jours, plus récents d'abord."""
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        url = (
            f"/me/mailFolders/inbox/messages?$filter=receivedDateTime ge {since}"
            f"&$orderby=receivedDateTime desc&$top={min(limit, 50)}&$select={MESSAGE_FIELDS}"
        )
        messages: list[dict] = []
        while url and len(messages) < limit:
            data = self._request("GET", url)
            messages.extend(data.get("value", []))
            url = data.get("@odata.nextLink")
        return messages[:limit]

    def move(self, message_id: str, folder_id: str) -> None:
        self._request(
            "POST", f"/me/messages/{message_id}/move", json={"destinationId": folder_id}
        )
