"""Klien OIDC (Relying Party) untuk pola BFF: Authorization Code + PKCE (S256) + state + nonce.

Engine menukar kode di sisi server; token IdP tidak pernah sampai ke browser. Yang dipakai hanya ID token
(identitas saat login). Access/refresh token IdP dibuang: engine tidak memanggil API IdP.

Validasi ID token (OIDC Core §3.1.3.7): tanda tangan via JWKS (algoritma asimetris saja), iss, aud, azp,
exp/iat (toleransi 60 dtk), nonce.
"""
from __future__ import annotations

import base64
import hashlib
import secrets
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx
import jwt

from ..config import Settings

# Hanya algoritma asimetris. "none" dan HS* (rahasia bersama) ditolak.
ALLOWED_ALGS = ["RS256", "RS384", "RS512", "PS256", "PS384", "PS512", "ES256", "ES384", "ES512", "EdDSA"]
LEEWAY_S = 60
CACHE_TTL_S = 3600


class OidcError(Exception):
    """Gagal login. `code` aman ditampilkan ke pengguna; detail teknis hanya untuk log/audit."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


def b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def new_pkce() -> tuple[str, str]:
    """(code_verifier, code_challenge S256) — RFC 7636."""
    verifier = b64url(secrets.token_bytes(48))
    return verifier, b64url(hashlib.sha256(verifier.encode()).digest())


@dataclass
class _Cached:
    value: dict[str, Any]
    at: float


class OidcProvider:
    def __init__(self, cfg: Settings, http: httpx.Client | None = None):
        self.cfg = cfg
        self.http = http or httpx.Client(timeout=10.0, follow_redirects=False)
        self._meta: _Cached | None = None
        self._jwks: _Cached | None = None

    # --- metadata & kunci ---------------------------------------------------------------------------
    def metadata(self) -> dict[str, Any]:
        if self._meta and time.monotonic() - self._meta.at < CACHE_TTL_S:
            return self._meta.value
        try:
            r = self.http.get(f"{self.cfg.oidc_issuer}/.well-known/openid-configuration")
            r.raise_for_status()
            meta = r.json()
        except (httpx.HTTPError, ValueError) as e:
            raise OidcError("idp_unreachable", str(e)) from e
        # Mix-up attack: issuer di metadata wajib sama persis dengan yang dikonfigurasi.
        if meta.get("issuer") != self.cfg.oidc_issuer:
            raise OidcError("idp_misconfigured", f"issuer metadata {meta.get('issuer')!r} != {self.cfg.oidc_issuer!r}")
        for k in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            if not meta.get(k):
                raise OidcError("idp_misconfigured", f"metadata tanpa {k}")
        self._meta = _Cached(meta, time.monotonic())
        return meta

    def _jwk_set(self, force: bool = False) -> dict[str, Any]:
        if not force and self._jwks and time.monotonic() - self._jwks.at < CACHE_TTL_S:
            return self._jwks.value
        try:
            r = self.http.get(self.metadata()["jwks_uri"])
            r.raise_for_status()
            jwks = r.json()
        except (httpx.HTTPError, ValueError) as e:
            raise OidcError("idp_unreachable", str(e)) from e
        self._jwks = _Cached(jwks, time.monotonic())
        return jwks

    def _signing_key(self, token: str) -> jwt.PyJWK:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as e:
            raise OidcError("invalid_token", f"header: {e}") from e
        alg, kid = header.get("alg"), header.get("kid")
        if alg not in ALLOWED_ALGS:
            raise OidcError("invalid_token", f"algoritma {alg!r} ditolak")
        for attempt in (False, True):  # rotasi kunci IdP: muat ulang JWKS sekali bila kid tidak dikenal
            keys = [k for k in self._jwk_set(force=attempt).get("keys", []) if k.get("use", "sig") == "sig"]
            match = [k for k in keys if kid is None or k.get("kid") == kid]
            if kid is None and len(match) != 1:
                match = []
            if match:
                try:
                    return jwt.PyJWK(match[0], algorithm=alg)
                except jwt.PyJWTError as e:
                    raise OidcError("invalid_token", f"kunci: {e}") from e
        raise OidcError("invalid_token", f"kid {kid!r} tidak ada di JWKS")

    # --- alur login ---------------------------------------------------------------------------------
    def authorization_url(self, *, state: str, nonce: str, code_challenge: str, redirect_uri: str) -> str:
        q = {
            "response_type": "code", "client_id": self.cfg.oidc_client_id, "redirect_uri": redirect_uri,
            "scope": self.cfg.oidc_scopes, "state": state, "nonce": nonce,
            "code_challenge": code_challenge, "code_challenge_method": "S256",
        }
        return f"{self.metadata()['authorization_endpoint']}?{urlencode(q)}"

    def exchange_code(self, *, code: str, code_verifier: str, redirect_uri: str) -> dict[str, Any]:
        data = {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri,
                "client_id": self.cfg.oidc_client_id, "code_verifier": code_verifier}
        auth = None
        if self.cfg.oidc_client_secret:
            methods = self.metadata().get("token_endpoint_auth_methods_supported") or ["client_secret_basic"]
            if "client_secret_basic" in methods:
                auth = (self.cfg.oidc_client_id, self.cfg.oidc_client_secret)
            else:
                data["client_secret"] = self.cfg.oidc_client_secret
        try:
            r = self.http.post(self.metadata()["token_endpoint"], data=data, auth=auth, headers={"Accept": "application/json"})
        except httpx.HTTPError as e:
            raise OidcError("idp_unreachable", str(e)) from e
        if r.status_code != 200:
            raise OidcError("token_exchange_failed", f"HTTP {r.status_code}: {r.text[:300]}")
        body = r.json()
        if not body.get("id_token"):
            raise OidcError("token_exchange_failed", "respons tanpa id_token (scope 'openid' hilang?)")
        return body

    def validate_id_token(self, id_token: str, *, nonce: str) -> dict[str, Any]:
        key = self._signing_key(id_token)
        try:
            claims = jwt.decode(
                id_token, key=key, algorithms=ALLOWED_ALGS, audience=self.cfg.oidc_client_id, issuer=self.cfg.oidc_issuer,
                leeway=LEEWAY_S, options={"require": ["iss", "sub", "aud", "exp", "iat"]},
            )
        except jwt.PyJWTError as e:
            raise OidcError("invalid_token", str(e)) from e
        aud = claims["aud"] if isinstance(claims["aud"], list) else [claims["aud"]]
        if len(aud) > 1 and claims.get("azp") != self.cfg.oidc_client_id:
            raise OidcError("invalid_token", "azp tidak cocok untuk audiens ganda")
        if "azp" in claims and claims["azp"] != self.cfg.oidc_client_id:
            raise OidcError("invalid_token", "azp bukan client ini")
        if not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
            raise OidcError("invalid_token", "nonce tidak cocok (replay?)")
        return claims

    def end_session_url(self, post_logout_redirect_uri: str, id_token_hint: str | None = None) -> str | None:
        """RP-Initiated Logout 1.0. Dengan id_token_hint, IdP (mis. Keycloak) mengakhiri sesi SSO tanpa halaman konfirmasi;
        tanpa itu pengguna bisa menutup tab di halaman konfirmasi dan sesi SSO tetap hidup (berbahaya di perangkat bersama)."""
        try:
            ep = self.metadata().get("end_session_endpoint")
        except OidcError:
            return None
        if not ep:
            return None
        q = {"client_id": self.cfg.oidc_client_id, "post_logout_redirect_uri": post_logout_redirect_uri}
        if id_token_hint:
            q["id_token_hint"] = id_token_hint
        return f"{ep}?{urlencode(q)}"


_provider: OidcProvider | None = None


def get_provider(cfg: Settings) -> OidcProvider:
    global _provider
    if _provider is None or _provider.cfg is not cfg:
        _provider = OidcProvider(cfg)
    return _provider


def set_provider(p: OidcProvider | None) -> None:
    """Untuk tes: suntikkan provider dengan transport HTTP tiruan."""
    global _provider
    _provider = p
