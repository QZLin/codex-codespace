FROM mcr.microsoft.com/devcontainers/javascript-node:1-24-bookworm

USER root

ARG CODEX_VERSION=latest
RUN npm install --global --prefix /opt/codex-cli "@openai/codex@${CODEX_VERSION}" \
    && /opt/codex-cli/bin/codex --version

COPY --chmod=0755 codex-launch /usr/local/bin/codex
