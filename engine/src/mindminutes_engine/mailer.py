"""Pengirim email. `file` (dev): .eml di DATA_DIR/outbox. `smtp`: server email perusahaan (tanpa biaya berulang, D-001).

Isi email sengaja minimal: tanpa tautan (mengurangi phishing), hanya kode & penjelasan.
"""
from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from .config import get_settings
from .models import utcnow

log = logging.getLogger(__name__)


class MailError(Exception):
    pass


def send(to: str, subject: str, body: str) -> None:
    cfg = get_settings()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = cfg.mail_from, to, subject
    msg["Date"], msg["Message-ID"] = formatdate(localtime=True), make_msgid(domain="mindminutes.local")
    msg.set_content(body)
    if cfg.mail == "file":
        out = cfg.data_dir / "outbox"
        out.mkdir(parents=True, exist_ok=True)
        safe = "".join(c if c.isalnum() or c in "@.-_" else "_" for c in to)
        path = out / f"{utcnow():%Y%m%dT%H%M%S%f}-{safe}.eml"
        path.write_bytes(bytes(msg))
        path.chmod(0o600)
        log.info("email (outbox file) → %s: %s", path.name, subject)
        return
    try:
        if cfg.smtp_tls == "ssl":
            server: smtplib.SMTP = smtplib.SMTP_SSL(cfg.smtp_host, cfg.smtp_port, context=ssl.create_default_context(), timeout=15)
        else:
            server = smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=15)
            if cfg.smtp_tls == "starttls":
                server.starttls(context=ssl.create_default_context())
        with server:
            if cfg.smtp_user:
                server.login(cfg.smtp_user, cfg.smtp_password)
            server.send_message(msg)
    except (OSError, smtplib.SMTPException) as e:
        log.error("gagal kirim email ke %s: %s", to, e)
        raise MailError(str(e)) from e
