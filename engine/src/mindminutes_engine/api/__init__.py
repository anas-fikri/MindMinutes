"""FastAPI app factory: `uvicorn mindminutes_engine.api:create_app --factory`."""
from __future__ import annotations

import time

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse
from fastapi.middleware.cors import CORSMiddleware

from .. import metrics
from ..config import get_settings
from . import admin, auth, auth_email, dpo, guest, notulis, privacy, recorder, review


def create_app() -> FastAPI:
    cfg = get_settings()
    cfg.check_keys()
    app = FastAPI(title="MindMinutes Engine", version="0.1.0",
                  description="Engine headless on-prem. Kontrak: docs/architecture/00-pemisahan-engine-dan-uiux.md")
    app.add_middleware(CORSMiddleware, allow_origins=list(cfg.cors_origins), allow_credentials=False,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"])

    @app.middleware("http")
    async def http_metrics(request, call_next):
        if request.url.path in metrics.UNMEASURED_PATHS:  # probe internal: tidak mengencerkan rasio 5xx/latensi
            return await call_next(request)
        t0 = time.perf_counter()
        status = 500  # exception tak tertangani = 500 di ServerErrorMiddleware; harus tetap terhitung
        try:
            resp = await call_next(request)
            status = resp.status_code
            return resp
        finally:
            route = request.scope.get("route")
            metrics.observe(request.method, getattr(route, "path", "other"), status, time.perf_counter() - t0)

    @app.middleware("http")
    async def security_headers(request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp

    app.include_router(recorder.router)
    app.include_router(review.router)
    app.include_router(notulis.router)
    app.include_router(auth.router)
    app.include_router(auth_email.router)
    app.include_router(privacy.router)
    app.include_router(admin.router)
    app.include_router(dpo.router)
    app.include_router(guest.router)

    @app.get("/metrics", include_in_schema=False)
    def prometheus_metrics():  # jaringan internal saja: Caddy tidak meneruskan /metrics
        return PlainTextResponse(metrics.render(), media_type="text/plain; version=0.0.4")

    @app.get("/healthz")
    def healthz():
        return {"ok": True, "asr": cfg.asr, "diarizer": cfg.diarizer, "llm": cfg.llm}

    return app
