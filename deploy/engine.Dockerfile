# Image engine MindMinutes (API, worker, migrasi). Konteks build: akar repo (lihat deploy/docker-compose.yml).
# EXTRAS: postgres,audio (default pilot). Transkripsi nyata: tambah whisper,embed dan pasang model di volume /models.
FROM python:3.12-slim AS build
WORKDIR /src
COPY engine/pyproject.toml ./
COPY engine/src ./src
ARG EXTRAS=postgres,audio
# build_ca (opsional): CA proxy kantor dengan TLS inspection; dipasang sebagai secret, tidak tertanam di image.
RUN --mount=type=secret,id=build_ca,required=false \
    if [ -s /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi; \
    pip wheel --no-cache-dir --wheel-dir /wheels ".[${EXTRAS}]"

FROM python:3.12-slim
RUN useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin mm \
 && mkdir -p /data && chown mm:mm /data
WORKDIR /app
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels
COPY engine/alembic.ini ./
COPY engine/migrations ./migrations
USER mm
# MM_REQUIRE_KEYS=1: engine menolak start tanpa MM_*_KEY (kunci tidak boleh dibuat di volume data yang sama).
ENV MM_DATA_DIR=/data MM_REQUIRE_KEYS=1 MM_ALEMBIC_INI=/app/alembic.ini PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
# Engine hanya di jaringan internal compose; header X-Forwarded-* datang dari Caddy.
CMD ["uvicorn", "mindminutes_engine.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
