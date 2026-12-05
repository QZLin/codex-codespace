# 注意：javascript-node 没有 `1-24-bookworm` 这种 tag，`1-<版本>-bookworm`
# 这套命名只到 Node 22；Node 24 的 tag 是 `24-bookworm` 或 `5.x.y-24-bookworm`。
# 需要完全可复现时改用固定版本，例如 `5.2.7-24-bookworm`。
FROM mcr.microsoft.com/devcontainers/javascript-node:24-bookworm

USER root

# 固定 Codex 版本以保证构建可复现；升级时改这里，或用 --build-arg 覆盖。
ARG CODEX_VERSION=0.174.0
RUN npm install --global --prefix /opt/codex-cli "@openai/codex@${CODEX_VERSION}" \
    && /opt/codex-cli/bin/codex --version

# 包装脚本：把 Codespaces Secret 转成 provider 配置后再交给真正的 codex。
# 不用 COPY --chmod 是为了兼容未启用 BuildKit 的构建器。
COPY codex-launch /usr/local/bin/codex
RUN chmod 0755 /usr/local/bin/codex

USER node
