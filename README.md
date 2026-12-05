# codex-codespace

在 GitHub Codespaces 里运行 [Codex CLI](https://github.com/openai/codex)，走自建或第三方网关，而不使用官方 OpenAI 账号登录。

**不构建自定义镜像**：直接用 Codespaces 默认的 Universal 镜像，Codex CLI 在容器创建后由 `postCreateCommand` 装进用户目录。

## 目录结构

| 路径 | 作用 |
| --- | --- |
| `.devcontainer/devcontainer.json` | 指定镜像、非敏感配置（`containerEnv`）、Token（`secrets`）、生命周期脚本 |
| `.devcontainer/setup.sh` | 容器创建后执行：装 Codex CLI、安装包装脚本（无 sudo） |
| `.devcontainer/codex-launch` | 包装脚本，装到 `~/.local/bin/codex`，校验配置后注入 provider 参数再调用真正的 codex |

真正的二进制在 `~/.codex-cli/bin/codex`，不在 `PATH` 上，所以包装脚本不会递归调用自己。

## 配置

三个变量里**只有 Token 是敏感信息**：

| 变量 | 放哪 | 值 |
| --- | --- | --- |
| `CODEX_GATEWAY_TOKEN` | Codespaces Secret | Token 原值，不要加 `Bearer ` 前缀 |
| `CODEX_BASE_URL` | `containerEnv` | 网关 HTTPS 根地址，例如 `https://gateway.example.com/v1` |
| `CODEX_MODEL` | `containerEnv` | 网关接受的完整模型 ID |

`containerEnv` 里两个键默认是空字符串，必须自己填。如果不想把网关地址提交进仓库，也可以删掉对应键、改加同名 Codespaces Secret——**二选一，不要同时用**。

## 使用

1. 编辑 `.devcontainer/devcontainer.json`，填上两个值：

   ```json
   "containerEnv": {
     "CODEX_BASE_URL": "https://gateway.example.com/v1",
     "CODEX_MODEL": "your-model-id"
   }
   ```

2. 用本仓库创建 Codespace，并在 **Settings → Secrets and variables → Codespaces** 里添加 `CODEX_GATEWAY_TOKEN`（`secrets` 会提示）。
3. 等创建完成（`postCreateCommand` 会装一次 Codex，约十几秒）。
4. 在终端里执行 `codex --version`。

包装脚本默认信任 `/workspaces` 及其下的工作区目录，并设置 `approval_policy="never"` 和 `sandbox_mode="danger-full-access"`：不弹出审批请求，不使用 Codex 内部沙箱，依靠 Codespaces 容器提供隔离。需要恢复工作区沙箱和按需审批时，可执行 `codex -s workspace-write -a on-request`。

## 关于 `image`

`devcontainer.json` 里显式写了 `"image": "mcr.microsoft.com/devcontainers/universal:2-linux"`，就是 Codespaces 的默认镜像。**必须显式写**：如果只留 `name`/`secrets` 等元数据而不指定镜像，devcontainer CLI 会以 `No image information specified in devcontainer.json.` 失败。

选择 `2-linux` 这个 tag 是为了命中 Codespaces 侧的镜像缓存。该镜像压缩后约 3.6 GiB，如果所在区域没有缓存，首次拉取会比构建一个 3 行的 Dockerfile 慢得多——这是本方案的主要代价。

镜像自带的 `PATH` 已包含 `/home/codespace/.local/bin` 和 nvm 的 node，所以包装脚本装到 `~/.local/bin/codex` 后无需改任何 profile 就能直接用；`setup.sh` 里那条 `.bashrc` 兜底只在极少数 PATH 不含该目录时才触发（幂等，不会重复写入）。

## 取舍

| 优点 | 代价 |
| --- | --- |
| 零 Docker 构建，启动路径短，没有 Dockerfile / 镜像 tag / BuildKit 问题 | 依赖 Universal 镜像，体积大；区域无缓存时首次拉取慢 |
| 逻辑全在 `setup.sh`，改完可直接重跑，不用 Rebuild | 每次**新建** Codespace 都要 `npm install` 一遍（网络相关） |
| 不需要 sudo、不污染系统目录 | `postCreateCommand` 只在创建时跑；停止再启动不会重装，但已装的包会保留 |
| Token 仍由 Codespaces 注入，与是否构建无关 | 安装失败只体现在创建日志里，不如构建期校验显眼 |

## 升级 Codex CLI

默认安装 npm `latest` 标签对应的最新稳定版。升级时直接重跑安装脚本：

```bash
bash .devcontainer/setup.sh
```

需要指定版本时，可通过 `CODEX_VERSION` 覆盖：

```bash
CODEX_VERSION=0.175.0 bash .devcontainer/setup.sh
```

## 沙箱说明

容器内 Codex 的 Linux 沙箱依赖 landlock，在某些 Docker 默认 seccomp 配置下会被拦截。如果 `codex` 提示沙箱不可用，可在 `devcontainer.json` 里加：

```json
"runArgs": ["--security-opt", "seccomp=unconfined"]
```

## 排错

| 现象 | 原因 |
| --- | --- |
| `找不到 codex：/home/codespace/.codex-cli/bin/codex` | `postCreateCommand` 没跑或失败，手动 `bash .devcontainer/setup.sh` |
| `缺少 CODEX_BASE_URL / CODEX_MODEL` | `containerEnv` 里还是空字符串，改完需 Rebuild |
| `缺少 CODEX_GATEWAY_TOKEN` | Secret 没配，或配完没重启 Codespace |
| `不要带 "Bearer " 前缀` | Token 里粘贴了 `Bearer ` |
| `不能包含空白字符` | Token 里混入了空格或换行 |
| `请填 HTTPS API 根地址` | 地址用了 http，或带上了接口路径 / 查询参数 |
| 401 / 403 | Token 失效或无该模型权限 |
| 404 且路径以 `/responses` 结尾 | 网关只实现了 chat completions |
| 创建时 `No image information specified` | `devcontainer.json` 里没写 `image` |
