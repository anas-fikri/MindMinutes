"""IdP OIDC TIRUAN untuk pengembangan & tes. JANGAN DIPAKAI DI PRODUKSI.

Tidak ada kata sandi: halaman login hanya menampilkan daftar pengguna demo untuk dipilih.
Produksi memakai IdP perusahaan (Keycloak/Entra ID/Google Workspace/…), lihat engine/README.md.

Server (hanya 127.0.0.1):
    .venv/bin/python devtools/dev_idp.py --port 8090 --redirect http://localhost:5174/auth/callback

Tes (tanpa jaringan): DevIdP(...).transport() → httpx.MockTransport untuk OidcProvider.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import secrets
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

DEMO_USERS: dict[str, dict[str, Any]] = {
    "rina": {"sub": "sub-rina-7f3a", "name": "Rina Wulandari", "email": "rina@mindminutes.example", "email_verified": True},
    "budi": {"sub": "sub-budi-91c2", "name": "Budi Santoso", "email": "budi@mindminutes.example", "email_verified": True},
    "andi": {"sub": "sub-andi-44de", "name": "Andi Pratama", "email": "andi@mindminutes.example", "email_verified": True},
    "sari": {"sub": "sub-sari-0b18", "name": "Sari Dewi", "email": "sari@mindminutes.example", "email_verified": True},
    "luar": {"sub": "sub-luar-5555", "name": "Orang Luar", "email": "luar@lain.example", "email_verified": True},
    "belum-verifikasi": {"sub": "sub-unv-6666", "name": "Akun Belum Verifikasi", "email": "andi@mindminutes.example", "email_verified": False},
}


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


@dataclass
class DevIdP:
    issuer: str
    client_id: str = "mindminutes-web"
    client_secret: str | None = "dev-secret"
    redirect_uris: list[str] = field(default_factory=list)
    users: dict[str, dict[str, Any]] = field(default_factory=lambda: dict(DEMO_USERS))
    # Untuk tes negatif: klaim/header yang ditimpa pada ID token berikutnya.
    tamper: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.issuer = self.issuer.rstrip("/")
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.kid = secrets.token_hex(8)
        self.codes: dict[str, dict[str, Any]] = {}

    # --- dokumen publik ----------------------------------------------------------------------------
    def discovery(self) -> dict[str, Any]:
        return {
            "issuer": self.issuer, "authorization_endpoint": f"{self.issuer}/authorize", "token_endpoint": f"{self.issuer}/token",
            "jwks_uri": f"{self.issuer}/jwks", "end_session_endpoint": f"{self.issuer}/logout",
            "response_types_supported": ["code"], "subject_types_supported": ["public"], "id_token_signing_alg_values_supported": ["RS256"],
            "code_challenge_methods_supported": ["S256"], "token_endpoint_auth_methods_supported": ["client_secret_basic", "client_secret_post", "none"],
        }

    def jwks(self) -> dict[str, Any]:
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        return {"keys": [{**jwk, "kid": self.kid, "use": "sig", "alg": "RS256"}]}

    # --- authorize ---------------------------------------------------------------------------------
    def check_authorize(self, q: dict[str, str]) -> str | None:
        if q.get("client_id") != self.client_id:
            return "client_id tidak dikenal"
        if self.redirect_uris and q.get("redirect_uri") not in self.redirect_uris:
            return "redirect_uri tidak terdaftar"
        if q.get("response_type") != "code" or q.get("code_challenge_method") != "S256" or not q.get("code_challenge"):
            return "wajib response_type=code + PKCE S256"
        if "openid" not in (q.get("scope") or "").split():
            return "scope tanpa openid"
        return None

    def approve(self, q: dict[str, str], username: str) -> str:
        """URL redirect kembali ke RP berisi code + state."""
        code = secrets.token_urlsafe(24)
        self.codes[code] = {"user": username, "client_id": q["client_id"], "redirect_uri": q["redirect_uri"], "nonce": q.get("nonce"),
                            "challenge": q["code_challenge"], "exp": time.time() + 60}
        return f"{q['redirect_uri']}?{urlencode({'code': code, 'state': q.get('state', '')})}"

    # --- token -------------------------------------------------------------------------------------
    def id_token(self, username: str, nonce: str | None) -> str:
        u = self.users[username]
        now = int(time.time())
        claims = {"iss": self.issuer, "aud": self.client_id, "azp": self.client_id, "iat": now, "exp": now + 300, "auth_time": now,
                  **{k: v for k, v in u.items()}}
        if nonce:
            claims["nonce"] = nonce
        headers = {"kid": self.kid}
        t = dict(self.tamper)
        self.tamper.clear()
        alg = t.pop("_alg", "RS256")
        key: Any = self.key
        if "_kid" in t:
            headers["kid"] = t.pop("_kid")
        if alg == "none":
            key = None
        elif alg.startswith("HS"):
            key = (self.client_secret or "x").encode()
        claims.update(t)
        return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm=alg, headers=headers)

    def token(self, form: dict[str, str], basic: tuple[str, str] | None) -> tuple[int, dict[str, Any]]:
        if form.get("grant_type") != "authorization_code":
            return 400, {"error": "unsupported_grant_type"}
        cid, secret = basic if basic else (form.get("client_id"), form.get("client_secret"))
        if cid != self.client_id or (self.client_secret and secret != self.client_secret):
            return 401, {"error": "invalid_client"}
        c = self.codes.pop(form.get("code", ""), None)  # sekali pakai
        if c is None or c["exp"] < time.time():
            return 400, {"error": "invalid_grant", "error_description": "kode tidak dikenal/kedaluwarsa"}
        if c["redirect_uri"] != form.get("redirect_uri") or c["client_id"] != cid:
            return 400, {"error": "invalid_grant", "error_description": "redirect_uri/client tidak cocok"}
        verifier = form.get("code_verifier") or ""
        if _b64url(hashlib.sha256(verifier.encode()).digest()) != c["challenge"]:
            return 400, {"error": "invalid_grant", "error_description": "PKCE gagal"}
        return 200, {"access_token": secrets.token_urlsafe(16), "token_type": "Bearer", "expires_in": 300,
                     "id_token": self.id_token(c["user"], c["nonce"])}

    # --- adaptor -----------------------------------------------------------------------------------
    def transport(self) -> httpx.MockTransport:
        """Untuk pytest: OidcProvider(cfg, http=httpx.Client(transport=idp.transport()))."""
        def handle(req: httpx.Request) -> httpx.Response:
            path = req.url.path
            if path.endswith("/.well-known/openid-configuration"):
                return httpx.Response(200, json=self.discovery())
            if path.endswith("/jwks"):
                return httpx.Response(200, json=self.jwks())
            if path.endswith("/token") and req.method == "POST":
                form = {k: v[0] for k, v in parse_qs(req.content.decode()).items()}
                basic = None
                auth = req.headers.get("authorization", "")
                if auth.lower().startswith("basic "):
                    cid, _, sec = base64.b64decode(auth[6:]).decode().partition(":")
                    basic = (cid, sec)
                status, body = self.token(form, basic)
                return httpx.Response(status, json=body)
            return httpx.Response(404)
        return httpx.MockTransport(handle)

    def asgi(self) -> FastAPI:  # pragma: no cover - dipakai saat dev/e2e
        app = FastAPI(title="Dev IdP (TIRUAN)")

        @app.get("/.well-known/openid-configuration")
        def disc():
            return self.discovery()

        @app.get("/jwks")
        def keys():
            return self.jwks()

        @app.get("/authorize")
        def authorize(request: Request):
            q = dict(request.query_params)
            err = self.check_authorize(q)
            if err:
                return HTMLResponse(f"<h1>Permintaan ditolak</h1><p>{html.escape(err)}</p>", status_code=400)
            hidden = "".join(f'<input type="hidden" name="{html.escape(k)}" value="{html.escape(v)}">' for k, v in q.items())
            buttons = "".join(f'<button name="username" value="{html.escape(k)}">{html.escape(u["name"])} &lt;{html.escape(u["email"])}&gt;</button>'
                              for k, u in self.users.items())
            return HTMLResponse(f"""<!doctype html><html lang="id"><meta charset="utf-8"><title>Dev IdP — masuk</title>
<style>body{{font:16px system-ui;max-width:520px;margin:40px auto}}button{{display:block;width:100%;margin:8px 0;padding:12px;font:inherit;text-align:left}}
.warn{{background:#fff3cd;padding:12px;border-radius:8px}}</style>
<p class="warn"><b>IdP TIRUAN untuk pengembangan.</b> Tanpa kata sandi. Jangan dipakai di produksi.</p>
<h1>Masuk sebagai</h1><form method="post" action="/authorize">{hidden}{buttons}</form></html>""")

        @app.post("/authorize")
        async def confirm(request: Request):
            form = dict(await request.form())
            username = str(form.pop("username", ""))
            q = {k: str(v) for k, v in form.items()}
            if self.check_authorize(q) or username not in self.users:
                return HTMLResponse("ditolak", status_code=400)
            return RedirectResponse(self.approve(q, username), status_code=303)

        @app.post("/token")
        async def token(request: Request):
            form = {k: str(v) for k, v in (await request.form()).items()}
            basic = None
            auth = request.headers.get("authorization", "")
            if auth.lower().startswith("basic "):
                cid, _, sec = base64.b64decode(auth[6:]).decode().partition(":")
                basic = (cid, sec)
            status, body = self.token(form, basic)
            return JSONResponse(body, status_code=status)

        @app.get("/logout")
        def logout(post_logout_redirect_uri: str = "/", client_id: str = "", id_token_hint: str = ""):
            if client_id != self.client_id or not urlsplit(post_logout_redirect_uri).scheme.startswith("http"):
                return HTMLResponse("logout ditolak", status_code=400)
            if not id_token_hint:  # perilaku Keycloak: tanpa hint → minta konfirmasi
                return HTMLResponse('<h1>Logging out</h1><p>Do you want to log out?</p>', status_code=200)
            try:  # hint boleh kedaluwarsa, tapi tanda tangan & audiens harus sah
                jwt.decode(id_token_hint, self.key.public_key(), algorithms=["RS256"], audience=self.client_id, options={"verify_exp": False})
            except jwt.PyJWTError:
                return HTMLResponse("id_token_hint tidak sah", status_code=400)
            return RedirectResponse(post_logout_redirect_uri, status_code=303)

        return app


def main() -> None:  # pragma: no cover
    import uvicorn
    ap = argparse.ArgumentParser(description="IdP OIDC tiruan (dev/tes saja)")
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--client-id", default="mindminutes-web")
    ap.add_argument("--client-secret", default="dev-secret")
    ap.add_argument("--redirect", action="append", default=[], help="redirect_uri yang diizinkan (boleh berulang)")
    a = ap.parse_args()
    idp = DevIdP(issuer=f"http://localhost:{a.port}", client_id=a.client_id, client_secret=a.client_secret or None, redirect_uris=a.redirect)
    print(f"[dev-idp] TIRUAN, jangan untuk produksi. issuer={idp.issuer} client={idp.client_id}")
    uvicorn.run(idp.asgi(), host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":  # pragma: no cover
    main()
