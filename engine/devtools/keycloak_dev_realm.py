"""Siapkan realm Keycloak untuk PENGEMBANGAN MindMinutes (realm, client OIDC, pengguna demo). JANGAN untuk produksi.

Hanya mau berjalan ke Keycloak di localhost. Sandi pengguna demo: MM_KC_DEMO_PASSWORD, atau acak dan dicetak di akhir.
Produksi: client didaftarkan oleh tim IdP (lihat engine/README.md, bagian "Login pengguna").

    keycloak/bin/kc.sh start-dev --http-host=127.0.0.1 --http-port=8180   # dengan KC_BOOTSTRAP_ADMIN_* di env
    .venv/bin/python devtools/keycloak_dev_realm.py --url http://localhost:8180 --admin-password …

Lalu engine: MM_OIDC_ISSUER=http://localhost:8180/realms/mindminutes MM_OIDC_CLIENT_ID=mindminutes-web MM_OIDC_CLIENT_SECRET=…
"""
from __future__ import annotations

import argparse
import os
import secrets
import sys
from urllib.parse import urlsplit

import httpx

# Sandi tidak disimpan di repo: dari MM_KC_DEMO_PASSWORD atau acak per pembuatan realm (dicetak di akhir).
DEMO_PASSWORD = os.environ.get("MM_KC_DEMO_PASSWORD") or secrets.token_urlsafe(12)
USERS = [
    # username, depan, belakang, email, email terverifikasi
    ("rina", "Rina", "Wulandari", "rina@mindminutes.example", True),
    ("budi", "Budi", "Santoso", "budi@mindminutes.example", True),
    ("andi", "Andi", "Pratama", "andi@mindminutes.example", True),
    ("sari", "Sari", "Dewi", "sari@mindminutes.example", True),
    ("luar", "Orang", "Luar", "luar@lain.example", True),            # tidak ada di direktori → ditolak engine
    ("belumverif", "Akun", "Belum Verifikasi", "andi.lain@mindminutes.example", False),
]


def main() -> int:
    ap = argparse.ArgumentParser(description="Realm Keycloak dev untuk MindMinutes (localhost saja)")
    ap.add_argument("--url", default="http://localhost:8180")
    ap.add_argument("--admin-user", default="admin")
    ap.add_argument("--admin-password", required=True)
    ap.add_argument("--realm", default="mindminutes")
    ap.add_argument("--client-id", default="mindminutes-web")
    ap.add_argument("--client-secret", default="", help="kosong = dibuat acak")
    ap.add_argument("--web-origin", action="append", default=[], help="origin aplikasi web (boleh berulang)")
    a = ap.parse_args()
    if urlsplit(a.url).hostname not in ("localhost", "127.0.0.1"):
        print("Ditolak: skrip ini hanya untuk Keycloak dev di localhost.", file=sys.stderr)
        return 2
    origins = a.web_origin or ["http://localhost:4174", "http://localhost:5174"]
    secret = a.client_secret or secrets.token_urlsafe(32)
    base = a.url.rstrip("/")

    with httpx.Client(timeout=20) as h:
        tok = h.post(f"{base}/realms/master/protocol/openid-connect/token",
                     data={"grant_type": "password", "client_id": "admin-cli", "username": a.admin_user, "password": a.admin_password})
        tok.raise_for_status()
        h.headers["Authorization"] = f"Bearer {tok.json()['access_token']}"

        if h.get(f"{base}/admin/realms/{a.realm}").status_code == 200:
            h.delete(f"{base}/admin/realms/{a.realm}").raise_for_status()  # dev: mulai bersih
        h.post(f"{base}/admin/realms", json={
            "realm": a.realm, "enabled": True, "displayName": "MindMinutes (dev)",
            "registrationAllowed": False, "loginWithEmailAllowed": True, "duplicateEmailsAllowed": False,
            "resetPasswordAllowed": False, "bruteForceProtected": True, "ssoSessionIdleTimeout": 3600,
        }).raise_for_status()

        h.post(f"{base}/admin/realms/{a.realm}/clients", json={
            "clientId": a.client_id, "name": "MindMinutes web", "protocol": "openid-connect", "enabled": True,
            "publicClient": False, "secret": secret, "clientAuthenticatorType": "client-secret",
            "standardFlowEnabled": True, "implicitFlowEnabled": False, "directAccessGrantsEnabled": False,
            "serviceAccountsEnabled": False, "frontchannelLogout": False,
            "redirectUris": [f"{o}/auth/callback" for o in origins], "webOrigins": [],
            "attributes": {"pkce.code.challenge.method": "S256", "post.logout.redirect.uris": "##".join(f"{o}/" for o in origins)},
        }).raise_for_status()

        for username, first, last, email, verified in USERS:
            h.post(f"{base}/admin/realms/{a.realm}/users", json={
                "username": username, "firstName": first, "lastName": last, "email": email, "emailVerified": verified,
                "enabled": True, "requiredActions": [],
                "credentials": [{"type": "password", "value": DEMO_PASSWORD, "temporary": False}],
            }).raise_for_status()

    print(f"issuer        : {base}/realms/{a.realm}")
    print(f"client_id     : {a.client_id}")
    print(f"client_secret : {secret}   (dev saja)")
    print(f"pengguna demo : {', '.join(u[0] for u in USERS)} · sandi: {DEMO_PASSWORD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
