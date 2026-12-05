#!/usr/bin/env bash
# Codespace 创建后执行：把 Codex CLI 装进用户目录，并安装 codex 包装脚本。
# 不用系统级 npm -g，避免依赖全局前缀的写权限，也不需要 sudo。
set -euo pipefail

CODEX_VERSION="${CODEX_VERSION:-0.174.0}"
PREFIX="$HOME/.codex-cli"
LOCAL_BIN="$HOME/.local/bin"
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

log() { printf '[setup] %s\n' "$*"; }

# 非登录 shell 里 nvm 可能没被载入，先尽量把 node/npm 找回来。
if ! command -v npm >/dev/null 2>&1; then
  for f in /usr/local/share/nvm/nvm.sh /usr/local/nvm/nvm.sh "$HOME/nvm/nvm.sh"; do
    if [[ -s "$f" ]]; then
      # nvm.sh 在 set -u 下会引用未定义变量，临时关掉
      set +u
      . "$f"
      set -u
      break
    fi
  done
fi
if ! command -v npm >/dev/null 2>&1; then
  log "找不到 npm；请确认当前 devcontainer 使用的是带 Node.js 的镜像。"
  exit 1
fi

log "安装 @openai/codex@${CODEX_VERSION} 到 ${PREFIX}"
npm install --global --prefix "$PREFIX" --no-fund --no-audit "@openai/codex@${CODEX_VERSION}"

log "校验安装"
"$PREFIX/bin/codex" --version

log "安装包装脚本到 ${LOCAL_BIN}/codex"
mkdir -p "$LOCAL_BIN"
install -m 0755 "$here/codex-launch" "$LOCAL_BIN/codex"

# 默认镜像的 PATH 里本来就有 ~/.local/bin；万一没有，再补一条（幂等）。
if [[ ":$PATH:" != *":$LOCAL_BIN:"* ]]; then
  marker='# codex-codespace PATH'
  if ! grep -qsF "$marker" "$HOME/.bashrc"; then
    printf '\n%s\nexport PATH="%s:$PATH"\n' "$marker" "$LOCAL_BIN" >> "$HOME/.bashrc"
    log "已把 ${LOCAL_BIN} 写入 ~/.bashrc"
  fi
fi

log "完成：新开一个终端执行 codex --version"
