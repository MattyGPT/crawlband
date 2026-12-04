# CrawlBand Website (crawlband.org) -- Hardened Non-Root Static Container
# Build from repository root:
#   docker build -f deploy/site/Dockerfile -t crawlband-site:latest .

FROM nginxinc/nginx-unprivileged:1.27-alpine

USER root
RUN addgroup -g 10001 -S crawlband \
    && adduser -u 10001 -S -G crawlband -H -D crawlband \
    && mkdir -p /var/cache/nginx /var/run /tmp \
    && chown -R 10001:10001 /var/cache/nginx /var/run /tmp

COPY --chown=10001:10001 deploy/site/nginx.conf /etc/nginx/conf.d/default.conf
COPY --chown=10001:10001 site/ /usr/share/nginx/html/

RUN chmod -R a-w /usr/share/nginx/html

USER 10001:10001
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -qO- http://127.0.0.1:8080/healthz >/dev/null 2>&1 || exit 1
