"""Perintah & setelan yang dipakai stack deploy (deploy/): migrate, MM_REQUIRE_KEYS, bootstrap admin lewat email."""
import base64
import json

import pytest
from sqlalchemy import create_engine, inspect

from mindminutes_engine.cli import main as cli
from mindminutes_engine.config import Settings, override_settings


def test_migrate_creates_main_schema_with_alembic_and_vault_schema(env, tmp_path, monkeypatch):
    data = tmp_path / "fresh"  # database baru, seperti volume produksi pertama kali (fixture env sudah memakai create_all)
    monkeypatch.setenv("MM_DATA_DIR", str(data))
    override_settings(Settings())
    assert cli(["migrate"]) == 0
    main = inspect(create_engine(f"sqlite:///{data / 'engine.db'}"))
    vault = inspect(create_engine(f"sqlite:///{data / 'vault.db'}"))
    assert "alembic_version" in main.get_table_names() and "minutes" in main.get_table_names()
    assert "voiceprints" in vault.get_table_names() and "minutes" not in vault.get_table_names()
    assert cli(["migrate"]) == 0  # idempoten (dijalankan setiap deploy)


def test_require_keys_refuses_generated_dev_keys(env, monkeypatch):
    monkeypatch.setenv("MM_REQUIRE_KEYS", "1")
    override_settings(Settings())
    from mindminutes_engine.config import get_settings
    with pytest.raises(ValueError, match="MM_SESSION_KEY"):
        get_settings().key("session")
    assert not (env["data"] / "keys" / "session.key").exists()  # tidak ada kunci yang dibuat diam-diam di volume data
    monkeypatch.setenv("MM_SESSION_KEY", base64.b64encode(b"k" * 32).decode())
    assert get_settings().key("session") == b"k" * 32


def test_grant_role_by_email(env, capsys):
    cli(["seed-demo"])
    capsys.readouterr()
    assert cli(["grant-role", "--person", "rina@mindminutes.example", "--role", "admin"]) == 0
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out == {"personId": "u-rina", "roles": ["admin"]}
    assert cli(["grant-role", "--person", "tidak.ada@mindminutes.example", "--role", "admin"]) == 1


def test_require_keys_fails_at_startup_not_first_use(env, monkeypatch):
    """Engine/worker tanpa kunci harus gagal saat start (healthcheck tidak boleh hijau lalu gagal di request pertama)."""
    monkeypatch.setenv("MM_REQUIRE_KEYS", "1")
    for n in ("SESSION", "STORAGE", "VAULT"):
        monkeypatch.delenv(f"MM_{n}_KEY", raising=False)
    override_settings(Settings())
    from mindminutes_engine.api import create_app
    with pytest.raises(ValueError, match="MM_SESSION_KEY"):
        create_app()
    for n in ("SESSION", "STORAGE", "VAULT"):
        monkeypatch.setenv(f"MM_{n}_KEY", base64.b64encode(n.encode().ljust(32, b"x")).decode())
    override_settings(Settings())
    create_app()  # semua kunci ada: start normal


def test_verify_keys_detects_wrong_keys_after_restore(env, monkeypatch, capsys):
    """Restore dengan .env berkunci lain harus ketahuan di akhir restore, bukan saat audio pertama gagal dibuka."""
    import numpy as np

    from mindminutes_engine.db import VaultSession
    from mindminutes_engine.storage import audio_store
    from mindminutes_engine.vault import Vault
    for n in ("SESSION", "STORAGE", "VAULT"):
        monkeypatch.setenv(f"MM_{n}_KEY", base64.b64encode(n.encode().ljust(32, b"a")).decode())
    override_settings(Settings())
    assert cli(["verify-keys"]) == 0  # data kosong: tidak ada yang bisa diuji, bukan gagal
    audio_store().write("m-1/chunk-0001.webm", b"suara")
    s = VaultSession(); Vault(s).enroll("u-1", np.ones(8, dtype=np.float32), "uji"); s.commit(); s.close()
    assert cli(["verify-keys"]) == 0
    assert "audio ok" in capsys.readouterr().out

    monkeypatch.setenv("MM_STORAGE_KEY", base64.b64encode(b"z" * 32).decode())
    override_settings(Settings())
    assert cli(["verify-keys"]) == 1
    assert "MM_STORAGE_KEY" in capsys.readouterr().err
    monkeypatch.setenv("MM_STORAGE_KEY", base64.b64encode(b"STORAGE".ljust(32, b"a")).decode())
    monkeypatch.setenv("MM_VAULT_KEY", base64.b64encode(b"z" * 32).decode())
    override_settings(Settings())
    assert cli(["verify-keys"]) == 1
    assert "MM_VAULT_KEY" in capsys.readouterr().err


def _keys(monkeypatch, storage=b"s", vault=b"v"):
    for n, k in (("SESSION", b"x"), ("STORAGE", storage), ("VAULT", vault)):
        monkeypatch.setenv(f"MM_{n}_KEY", base64.b64encode(k * 32).decode())
    override_settings(Settings())


def test_backup_mac_binds_backup_to_keys(env, monkeypatch, capsys):
    """MAC SHA256SUMS: backup yang diubah, atau .env berkunci lain, ditolak restore sebelum data dihapus."""
    import io
    import sys
    sums = b"abc  ./mm.dump.age\n"

    def mac(data=sums):
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data)))
        assert cli(["backup-mac"]) == 0
        return capsys.readouterr().out.strip()
    _keys(monkeypatch)
    m = mac()
    assert len(m) == 64 and mac() == m
    assert mac(sums + b"x") != m  # isi diubah
    _keys(monkeypatch, vault=b"w")
    assert mac() != m  # kunci vault lain
    _keys(monkeypatch, storage=b"t")
    assert mac() != m  # kunci storage lain


def test_has_revision(env, capsys):
    assert cli(["has-revision", "0006"]) == 0
    assert cli(["has-revision", "9999"]) == 1  # backup dari skema lebih baru dari image ini
    assert cli(["has-revision", ""]) == 1  # manifest tanpa revisi (psql gagal saat backup): tolak, jangan crash


def test_revoke_sessions_by_email_and_all(env, capsys):
    """Insiden: cabut sesi lewat email (yang diketahui admin) atau semua sesi sekaligus, tercatat di audit."""
    from datetime import timedelta

    from sqlalchemy import select

    from mindminutes_engine.db import session_scope
    from mindminutes_engine.models import AuditEvent, Person, WebSession, utcnow
    with session_scope() as s:
        s.add_all([Person(id="u-a", display_name="A", email="a@contoh.id"), Person(id="u-b", display_name="B", email="b@contoh.id")])
        s.flush()
        now = utcnow()
        for i, pid in enumerate(["u-a", "u-a", "u-b"]):
            s.add(WebSession(session_hash=f"h{i}", person_id=pid, method="email", created_at=now, last_seen_at=now, expires_at=now + timedelta(hours=8)))
    capsys.readouterr()
    assert cli(["revoke-sessions", "--person", "a@contoh.id"]) == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1]) == {"revoked": 2}
    assert cli(["revoke-sessions", "--person", "x@contoh.id"]) == 1  # email tak dikenal: gagal, bukan "0 dicabut"
    assert cli(["revoke-sessions", "--person", "u-salah-ketik"]) == 2  # id tak dikenal juga gagal (salah ketik saat insiden)
    assert cli(["revoke-sessions", "--all"]) == 0
    with session_scope() as s:
        assert s.scalars(select(WebSession).where(WebSession.revoked_at.is_(None))).all() == []
        assert s.scalars(select(AuditEvent.action).where(AuditEvent.action == "auth.sessions_revoked_all")).all()


def test_deactivate_person_without_web(env, capsys):
    """Pasca restore: akun dinonaktifkan sebelum web hidup (kata sandi lama berlaku lagi), sama seperti konsol Admin."""
    from datetime import timedelta

    from sqlalchemy import select

    from mindminutes_engine.db import session_scope
    from mindminutes_engine.models import AuditEvent, Person, WebSession, utcnow
    with session_scope() as s:
        s.add(Person(id="u-a", display_name="A", email="a@contoh.id"))
        s.flush()
        now = utcnow()
        s.add(WebSession(session_hash="h0", person_id="u-a", method="email", created_at=now, last_seen_at=now, expires_at=now + timedelta(hours=8)))
    capsys.readouterr()
    assert cli(["deactivate", "--person", "a@contoh.id"]) == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1]) == {"person": "u-a", "active": False, "sessions_revoked": 1}
    assert cli(["deactivate", "--person", "u-a"]) == 0  # sudah nonaktif: tetap sukses, tanpa audit ganda
    assert cli(["deactivate", "--person", "x@contoh.id"]) == 1
    assert cli(["deactivate", "--person", "u-salah-ketik"]) == 2
    with session_scope() as s:
        assert s.get(Person, "u-a").active is False
        assert s.scalars(select(WebSession).where(WebSession.revoked_at.is_(None))).all() == []
        ev = s.scalars(select(AuditEvent).where(AuditEvent.action == "person.deactivated")).all()
        assert [(e.actor, e.resource) for e in ev] == [("admin:cli", "person:u-a")]


def test_deactivate_guards_last_admin_and_activate(env, capsys):
    """Admin tunggal yang reset kata sandi sesudah backup: jangan sampai terkunci tanpa jalan kembali."""
    from sqlalchemy import select

    from mindminutes_engine.auth.roles import set_roles
    from mindminutes_engine.db import session_scope
    from mindminutes_engine.models import AuditEvent, Person
    with session_scope() as s:
        s.add_all([Person(id="u-adm", display_name="Admin", email="adm@contoh.id"), Person(id="u-b", display_name="B", email="b@contoh.id")])
        s.flush()
        set_roles(s, "u-adm", ["admin"], "test")
    capsys.readouterr()
    assert cli(["deactivate", "--person", "u-adm"]) == 3  # admin aktif terakhir: ditolak
    assert "admin aktif terakhir" in capsys.readouterr().err
    with session_scope() as s:
        assert s.get(Person, "u-adm").active is True
    assert cli(["deactivate", "--person", "u-adm", "--force"]) == 0
    assert cli(["activate", "--person", "adm@contoh.id"]) == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1])["active"] is True
    assert cli(["activate", "--person", "u-salah"]) == 2
    with session_scope() as s:
        assert s.get(Person, "u-adm").active is True
        acts = s.scalars(select(AuditEvent.action).where(AuditEvent.resource == "person:u-adm").order_by(AuditEvent.id)).all()
        assert [x for x in acts if x.startswith("person.")] == ["person.deactivated", "person.activated"]


def test_cli_commands_using_module_imports_still_run(env, capsys):
    """Regresi: import lokal nama modul (mis. select) di main() membuat cabang lain UnboundLocalError."""
    from sqlalchemy import select

    from mindminutes_engine.db import session_scope
    from mindminutes_engine.models import Person, Segment
    with session_scope() as s:
        s.add(Person(id="u-a", display_name="A", email="a@contoh.id"))
    assert cli(["seed-demo", "--review-sample"]) == 0
    with session_scope() as s:
        mid = s.scalars(select(Segment.meeting_id).limit(1)).first()
    assert mid, "seed-demo --review-sample harus membuat rapat bersegmen"
    capsys.readouterr()
    assert cli(["unbind-sso", "--person", "u-a"]) == 0
    assert cli(["dsr-list", "--all"]) == 0
    assert cli(["show", mid]) == 0  # rapat ada: cabang show sampai ke select(Segment)
    assert "s  " in capsys.readouterr().out
