# nightskill sandbox desktop: Xvfb + openbox + tint2 + AT-SPI + x11vnc + noVNC.
# Runs N independent "slots" (one X display, D-Bus session and AT-SPI bus each)
# so parallel sub-agents never share an app instance.
FROM debian:bookworm-slim

ARG INSTALL_LIBREOFFICE=true
ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
      xvfb x11vnc novnc python3-websockify openbox tint2 hsetroot \
      dbus dbus-x11 at-spi2-core libatk-adaptor libgail-common \
      python3 python3-venv python3-pip python3-gi python3-pyatspi gir1.2-atspi-2.0 \
      xdotool x11-utils x11-xserver-utils xauth procps psmisc curl ca-certificates libnss3-tools libatomic1 \
      libglib2.0-bin dconf-gsettings-backend dconf-cli \
      fonts-dejavu-core fonts-noto-core fonts-noto-color-emoji \
      galculator mousepad gnumeric abiword homebank gedit \
    && if [ "$INSTALL_LIBREOFFICE" = "true" ]; then apt-get install -y --no-install-recommends libreoffice-calc libreoffice-writer libreoffice-gtk3; fi \
    && rm -rf /var/lib/apt/lists/*

# Behind a TLS-inspecting proxy, pip and the Playwright download trust its CA when the build gets it as the secret
# proxy_ca (docker/with-proxy-ca.sh; nightskill and docker compose pass NIGHTSKILL_CA_BUNDLE). It is not kept.
COPY docker/with-proxy-ca.sh /usr/local/bin/with-proxy-ca
# The venv sees the system pyatspi (it is only packaged by the distribution).
RUN --mount=type=secret,id=proxy_ca \
    python3 -m venv --system-site-packages /opt/venv \
    && with-proxy-ca /opt/venv/bin/pip install --no-cache-dir \
       "fastapi>=0.115" "uvicorn>=0.30" "mss>=9" "pillow>=10" "playwright>=1.45" "pydantic>=2.8" \
    && with-proxy-ca /opt/venv/bin/playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -s /bin/bash sandbox

# The app finder installs apps the user confirmed in the UI with apt. The sandbox user may run
# exactly these two apt commands as root and nothing else. ALLOW_APP_INSTALL=false leaves sudo out.
ARG ALLOW_APP_INSTALL=true
RUN if [ "$ALLOW_APP_INSTALL" = "true" ]; then \
      apt-get update && apt-get install -y --no-install-recommends sudo && rm -rf /var/lib/apt/lists/* \
      && printf '%s\n' \
         'sandbox ALL=(root) NOPASSWD: /usr/bin/apt-get update -qq' \
         'sandbox ALL=(root) NOPASSWD: /usr/bin/apt-get install -y --no-install-recommends *' \
         > /etc/sudoers.d/nightskill-apps && chmod 440 /etc/sudoers.d/nightskill-apps; \
    fi
COPY docker/desktop/openbox-rc.xml /etc/xdg/openbox/rc.xml
COPY docker/desktop/tint2rc /etc/xdg/tint2/tint2rc
COPY docker/desktop/start.sh docker/desktop/slot.sh /opt/desktop/
COPY docker/desktop/embed.html /usr/share/novnc/embed.html
COPY nightskill/__init__.py /opt/nightskill/nightskill/__init__.py
COPY nightskill/drivers /opt/nightskill/nightskill/drivers
COPY nightskill/sandbox /opt/nightskill/nightskill/sandbox
RUN chmod +x /opt/desktop/*.sh && mkdir -p /tmp/.X11-unix && chmod 1777 /tmp/.X11-unix

# Debian puts games (gnome-mines, ...) in /usr/games: apps installed later must launch by name too.
ENV PYTHONPATH=/opt/nightskill DESKTOP_SLOTS=2 SCREEN=1280x800 \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/games:/usr/games
USER sandbox
WORKDIR /home/sandbox
EXPOSE 6081 6082 6083 6084 7001 7002 7003 7004
HEALTHCHECK --interval=10s --timeout=5s --start-period=40s --retries=5 \
  CMD for i in $(seq 1 $DESKTOP_SLOTS); do curl -fs http://localhost:$((7000+i))/health >/dev/null || exit 1; done
ENTRYPOINT ["/opt/desktop/start.sh"]
