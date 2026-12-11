#!/usr/bin/env bash
# One-shot installer for Codex CLI in GitHub Codespaces Universal images.
# Installs Codex locally, creates a gateway-aware launcher, and stores missing
# gateway settings under ~/.config/codex-codespace (permissions 0700/0600).
set -Eeuo pipefail

CODEX_VERSION="${CODEX_VERSION:-latest}"
PREFIX="$HOME/.codex-cli"
LOCAL_BIN="$HOME/.local/bin"
CONFIG_DIR="$HOME/.config/codex-codespace"
REAL_CODEX="$PREFIX/bin/codex"
LAUNCHER="$LOCAL_BIN/codex"

log() { printf '[codex-codespace] %s\n' "$*"; }
die() { printf '[codex-codespace] ERROR: %s\n' "$*" >&2; exit 1; }

trim() {
  local value="$1"
  value="${value#"${value%%[![:space:]]*}"}"
  value="${value%"${value##*[![:space:]]}"}"
  printf '%s' "$value"
}

read_config() {
  local name="$1"
  [[ -r "$CONFIG_DIR/$name" ]] || return 0
  cat "$CONFIG_DIR/$name"
}

write_config() {
  local name="$1" value="$2" target tmp
  target="$CONFIG_DIR/$name"
  tmp="$(mktemp "$CONFIG_DIR/.${name}.XXXXXX")"
  chmod 600 "$tmp"
  printf '%s\n' "$value" > "$tmp"
  mv -f "$tmp" "$target"
  chmod 600 "$target"
}

prompt_value() {
  local variable="$1" prompt="$2" secret="${3:-false}" value=''
  [[ -r /dev/tty ]] || die "Missing $variable and no interactive terminal is available; set the $variable environment variable and try again."
  if [[ "$secret" == true ]]; then
    printf '%s' "$prompt" > /dev/tty
    IFS= read -r -s value < /dev/tty || die "Failed to read $variable."
    printf '\n' > /dev/tty
  else
    printf '%s' "$prompt" > /dev/tty
    IFS= read -r value < /dev/tty || die "Failed to read $variable."
  fi
  printf -v "$variable" '%s' "$value"
}

# The Universal image normally exposes npm through nvm. Recover nvm in case
# the script is invoked from a non-login shell.
if ! command -v npm >/dev/null 2>&1; then
  for nvm_file in /usr/local/share/nvm/nvm.sh /usr/local/nvm/nvm.sh "$HOME/nvm/nvm.sh"; do
    if [[ -s "$nvm_file" ]]; then
      set +u
      # shellcheck disable=SC1090
      . "$nvm_file"
      set -u
      break
    fi
  done
fi
command -v npm >/dev/null 2>&1 || die 'npm was not found. Make sure this Codespace uses a Universal image that includes Node.js/npm.'
command -v node >/dev/null 2>&1 || die 'node was not found; the npm environment appears to be incomplete.'

mkdir -p "$CONFIG_DIR" "$LOCAL_BIN"
chmod 700 "$CONFIG_DIR"
umask 077

# A single Codespaces Secret can carry all gateway settings in the form:
#   model-id@token:gateway.example.com/v1
# The URL scheme is optional (HTTPS is assumed). CODEX_CONF is never persisted.
# Legacy individual variables/config files remain supported as a fallback.
if [[ "${CODEX_OPENAI:-}" != true ]]; then
save_base_url=false
save_model=false
save_token=false

if [[ -n "${CODEX_CONF:-}" ]]; then
  combined="$(trim "$CODEX_CONF")"
  [[ "$combined" == *@* ]] || die 'Invalid CODEX_CONF format; expected model-id@token:gateway.example.com/v1.'
  model="${combined%%@*}"
  remainder="${combined#*@}"
  [[ "$remainder" == *:* ]] || die 'CODEX_CONF is missing the colon between the token and gateway URL; expected model-id@token:gateway.example.com/v1.'
  token="${remainder%%:*}"
  base_url="${remainder#*:}"
  [[ "$base_url" == *://* ]] || base_url="https://${base_url}"
else
  # Environment variables (e.g. legacy Codespaces Secrets) take precedence
  # over per-user configuration files. Prompt only for missing values.
  base_url="${CODEX_BASE_URL:-$(read_config base_url)}"
  model="${CODEX_MODEL:-$(read_config model)}"
  token="${CODEX_GATEWAY_TOKEN:-$(read_config token)}"

  if [[ -z "$base_url" ]]; then
    prompt_value base_url 'Gateway HTTPS API root URL (e.g. https://gateway.example.com/v1): '
    save_base_url=true
  fi
  if [[ -z "$model" ]]; then
    prompt_value model 'Gateway model ID: '
    save_model=true
  fi
  if [[ -z "$token" ]]; then
    prompt_value token 'Gateway token (input hidden): ' true
    save_token=true
  fi
fi
unset CODEX_CONF

base_url="$(trim "$base_url")"
model="$(trim "$model")"
token="$(trim "$token")"

[[ -n "$token" ]] || die 'Gateway token is empty; check CODEX_CONF or CODEX_GATEWAY_TOKEN.'
if [[ "$token" =~ ^[Bb][Ee][Aa][Rr][Ee][Rr]([[:space:]]|$) ]]; then
  die 'Do not include the "Bearer " prefix; provide the raw token only.'
fi
if [[ "$token" =~ [[:space:]] ]]; then
  die 'The token must not contain whitespace; check for accidentally pasted spaces or newlines.'
fi

# Validate and normalize the gateway URL/model with Node (already required by
# the Codex CLI). Keep the URL as an API root, not a specific endpoint URL.
if ! node - "$base_url" "$model" <<'NODE'
const raw = process.argv[2];
const model = process.argv[3];
function fail(message) {
  console.error(`[codex-codespace] ERROR: ${message}`);
  process.exit(1);
}
let url;
try {
  url = new URL(raw);
} catch {
  fail('CODEX_BASE_URL is not a valid URL.');
}
const path = url.pathname.replace(/\/+$/, '');
if (url.protocol !== 'https:' || url.username || url.password ||
    /[?#]/.test(raw) || /\/(?:responses|chat\/completions)$/i.test(path)) {
  fail('CODEX_BASE_URL must be an HTTPS API root URL without an endpoint path, query string, or embedded credentials.');
}
if (!model || /[\x00-\x1f\x7f]/.test(model)) {
  fail('CODEX_MODEL must be a non-empty, single-line model ID.');
}
NODE
then
  exit 1
fi

# Persist only values collected by prompting. Values provided by the caller's
# environment (including Codespaces Secrets) are deliberately not copied.
[[ "$save_base_url" == true ]] && write_config base_url "$base_url"
[[ "$save_model" == true ]] && write_config model "$model"
[[ "$save_token" == true ]] && write_config token "$token"

fi
unset CODEX_CONF

log "Installing @openai/codex@${CODEX_VERSION} into ${PREFIX}"
npm install --global --prefix "$PREFIX" --no-fund --no-audit "@openai/codex@${CODEX_VERSION}"
[[ -x "$REAL_CODEX" ]] || die "Codex executable was not found after installation: $REAL_CODEX"
"$REAL_CODEX" --version

# Preserve an unrelated pre-existing codex command instead of overwriting it.
if [[ -e "$LAUNCHER" || -L "$LAUNCHER" ]]; then
  if ! grep -qF 'codex-codespace managed launcher' "$LAUNCHER" 2>/dev/null; then
    backup="$LAUNCHER.backup-$(date +%Y%m%d%H%M%S)"
    mv "$LAUNCHER" "$backup"
    log "Existing ${LAUNCHER} backed up to ${backup}"
  fi
fi

cat "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/codex-launch" > "$LAUNCHER"
chmod 755 "$LAUNCHER"

# Universal images already put ~/.local/bin on PATH. Add an idempotent
# ~/.bashrc fallback for other images/shell configurations.
if [[ ":$PATH:" != *":$LOCAL_BIN:"* ]]; then
  marker='# codex-codespace PATH'
  if ! grep -qsF "$marker" "$HOME/.bashrc" 2>/dev/null; then
    {
      printf '\n%s\n' "$marker"
      printf 'export PATH=%q:"$PATH"\n' "$LOCAL_BIN"
    } >> "$HOME/.bashrc"
    log "Added ${LOCAL_BIN} to ~/.bashrc; the change will take effect in new terminals."
  fi
fi

log 'Installation complete. Run codex --version to verify, then start Codex with codex.'
log "Gateway config directory: ${CONFIG_DIR} (directory mode 700; locally stored interactive token file mode 600)"
