# The control room UI: built with Vite, served by nginx, which also proxies /api and /ws to the API.
FROM node:20-alpine AS build
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
# Behind a TLS-inspecting proxy, npm trusts its CA given as the build secret proxy_ca (docker/with-proxy-ca.sh).
COPY docker/with-proxy-ca.sh /usr/local/bin/with-proxy-ca
RUN --mount=type=secret,id=proxy_ca with-proxy-ca npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM nginx:1.27-alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /ui/dist /usr/share/nginx/html
HEALTHCHECK --interval=10s --timeout=3s --retries=5 CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1
