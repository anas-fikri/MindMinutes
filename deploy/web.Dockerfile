# Image web: build review-web + perekam, lalu Caddy menyajikan keduanya dan meneruskan API ke engine.
# Konteks build: akar repo.
FROM node:22-alpine AS build
WORKDIR /ui
COPY ui/design-system ./design-system
COPY ui/shared ./shared
COPY ui/review-web/package.json ui/review-web/package-lock.json ./review-web/
COPY ui/room-recorder/package.json ui/room-recorder/package-lock.json ./room-recorder/
# build_ca (opsional): CA proxy kantor dengan TLS inspection; dipasang sebagai secret, tidak tertanam di image.
RUN --mount=type=secret,id=build_ca,required=false \
    if [ -s /run/secrets/build_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/build_ca; fi; \
    cd review-web && npm ci --no-audit --no-fund && cd ../room-recorder && npm ci --no-audit --no-fund
COPY ui/review-web ./review-web
COPY ui/room-recorder ./room-recorder
# "/" = engine di origin yang sama (Caddy meneruskan /v1, /auth, /s); kosong berarti mode demo (mock).
ARG VITE_ROOM_ID=room-merapi-3
ENV VITE_ENGINE_URL=/ VITE_ROOM_ID=${VITE_ROOM_ID}
RUN cd review-web && npm run build && cd ../room-recorder && npm run build

FROM caddy:2-alpine
COPY --from=build /ui/review-web/dist /srv/review-web
COPY --from=build /ui/room-recorder/dist /srv/room-recorder
COPY deploy/Caddyfile /etc/caddy/Caddyfile
