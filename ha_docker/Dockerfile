ARG BUILD_FROM
FROM ${BUILD_FROM}

# Set shell
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# Install requirements for add-on
# Системні залежності для Python, Playwright, Chromium
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    bash \
    curl \
    wget \
    gnupg \
    unzip \
    ca-certificates \
    fonts-liberation \
    libnss3 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libxcomposite1 \
    libxdamage1 \
    libxrandr2 \
    libgbm1 \
    libxkbcommon0 \
    libxshmfence1 \
    libasound2 \
    libx11-xcb1 \
    libgtk-3-0 \
    libdrm2 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir playwright fastapi uvicorn \
    && /opt/venv/bin/playwright install chromium \
    && /opt/venv/bin/playwright install-deps chromium \
	&& /opt/venv/bin/pip install --no-cache-dir curl_cffi h2 tzdata


# S6-Overlay
WORKDIR /root
COPY rootfs /
RUN chmod +x /etc/services.d/app/run && \
    chmod +x /etc/services.d/app/finish
ENTRYPOINT ["/init"]
