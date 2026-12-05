# codex-codespace

在 GitHub Codespaces 里运行 [Codex CLI](https://github.com/openai/codex)，走自建或第三方网关，而不使用官方 OpenAI 账号登录。

## 目录结构

| 路径 | 作用 |
| --- | --- |
| `.devcontainer/devcontainer.json` | Codespaces 配置，声明三个 Secret |
| `.devcontainer/Dockerfile` | 安装 Node 24 基础镜像，并用 npm 装固定版本的 `@openai/codex` |
| `.devcontainer/codex-launch` | 包装脚本，装到 `/usr/local/bin/codex`，校验 Secret 后注入 provider 配置再调用真正的 codex |

真正的 codex 在 `/opt/codex-cli/bin/codex`，不在 `PATH` 里，所以包装脚本不会递归调用自己。

## 使用

1. 用本仓库创建 Codespace。
2. 在 GitHub 的 **Settings → Secrets and variables → Codespaces** 里添加三个 Secret（`devcontainer.json` 的 `secrets` 会给出提示）：

   | Secret | 值 |
   | --- | --- |
   | `CODEX_BASE_URL` | 网关的 HTTPS 根地址，例如 `https://gateway.example.com/v1` |
   | `CODEX_GATEWAY_TOKEN` | Token **原值**，不要加 `Bearer ` 前缀 |
   | `CODEX_MODEL` | 网关接受的完整模型 ID |

3. **停止并重启 Codespace**——Secret 只在容器创建或重启时注入。
4. 在终端里执行 `codex` 或 `codex --version`。

## 对网关的要求

- 必须是 HTTPS，且 `CODEX_BASE_URL` 填到 `/v1` 这一层为止，不要带 `/responses`、`/chat/completions`、查询参数或 URL 里的凭据（脚本会直接拒绝）。
- 网关必须实现 **Responses API**（`wire_api = "responses"`）。只支持 `/chat/completions` 的网关无法使用——Codex 已移除 `chat` 传输。
- Token 通过 `Authorization: Bearer <token>` 发出，由 `env_key` 指定的环境变量提供。

## 升级 Codex CLI

版本被钉在 `Dockerfile` 的 `ARG CODEX_VERSION=0.174.0`，以保证构建可复现。升级时改这个默认值，或构建时用 `--build-arg CODEX_VERSION=<x.y.z>` 覆盖，然后 Rebuild Container。

## 沙箱说明

容器内 Codex 的 Linux 沙箱依赖 landlock，在某些 Docker 默认 seccomp 配置下会被拦截。如果 `codex` 提示沙箱不可用，可在 `devcontainer.json` 里加：

```json
"runArgs": ["--security-opt", "seccomp=unconfined"]
```

## 排错

| 现象 | 原因 |
| --- | --- |
| `缺少 CODEX_BASE_URL / CODEX_GATEWAY_TOKEN / CODEX_MODEL` | Secret 没配，或配完没重启 Codespace |
| `不要带 "Bearer " 前缀` | Token 里粘贴了 `Bearer ` |
| `不能包含空白字符` | Token 里混入了空格或换行 |
| `请填 HTTPS API 根地址` | 地址用了 http，或带上了接口路径 / 查询参数 |
| 401 / 403 | Token 失效或无该模型权限 |
| 404 且路径以 `/responses` 结尾 | 网关只实现了 chat completions |
