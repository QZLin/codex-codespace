# codex-codespace

在 GitHub Codespaces 的 Universal 镜像里运行 [Codex CLI](https://github.com/openai/codex)，通过自建或第三方网关使用，无需官方 OpenAI 账号登录。

本地安装器和启动器以 [v1.1 发布脚本](https://github.com/QZLin/codex-codespace/releases/download/v1.1/codex-codespace.sh) 为基准。单脚本由仓库源码构建，不需要在运行时下载本仓库的其他文件。

## 使用

在 GitHub **Settings → Secrets and variables → Codespaces** 中添加 `CODEX_CONF`，授权本仓库访问，格式为：

```text
model-id@token:gateway.example.com/v1
```

URL 默认使用 HTTPS，也可以填写完整的 `https://gateway.example.com/v1`。Token 只填原值，不加 `Bearer ` 前缀。`CODEX_CONF` 优先于其他配置，并在每次启动时解析，不保存到配置文件。

用本仓库创建 Codespace，`postCreateCommand` 自动安装 Codex CLI；创建完成后运行：

```bash
codex --version
codex
```

已有 Codespace 可下载最新发布的单脚本进行安装：

```bash
curl -fL https://github.com/QZLin/codex-codespace/releases/latest/download/codex-codespace.sh -o /tmp/codex-codespace.sh
bash /tmp/codex-codespace.sh
```

没有设置 `CODEX_CONF` 时，安装器按顺序使用单独的环境变量、已有配置文件、终端交互输入：

| 环境变量 | 配置文件 | 内容 |
| --- | --- | --- |
| `CODEX_BASE_URL` | `~/.config/codex-codespace/base_url` | HTTPS API 根地址，例如 `https://gateway.example.com/v1` |
| `CODEX_MODEL` | `~/.config/codex-codespace/model` | 完整模型 ID |
| `CODEX_GATEWAY_TOKEN` | `~/.config/codex-codespace/token` | Token 原值 |

只有交互输入的值会保存到本地，配置目录权限为 `0700`，保存的文件权限为 `0600`。非交互安装（例如 `postCreateCommand`）须预先提供 `CODEX_CONF` 或全部三个单独配置，或者已有配置文件。

## 源码和构建

| 路径 | 作用 |
| --- | --- |
| `.devcontainer/devcontainer.json` | Universal 镜像、Secret 提示和安装生命周期命令 |
| `.devcontainer/setup.sh` | 安装器：校验配置、安装 Codex、复制启动器 |
| `.devcontainer/codex-launch` | 启动器：读取网关配置，传递 provider 和工作区信任参数 |
| `scripts/build.py` | 把启动器内嵌到安装器，生成独立单脚本 |
| `.github/workflows/release.yml` | 构建、验证、上传产物，并在推送 tag 后自动发布 |
| `tests/test_installer.py` | 使用模拟 npm/Codex 验证安装和配置传递 |

安装到 `~/.codex-cli/bin/codex` 的是真正的 CLI；`~/.local/bin/codex` 是启动器，不会递归调用自己。安装器会备份已有的非本项目启动器，并在需要时给 `~/.bashrc` 添加 PATH。

本地构建需要 Python 3，验证还需要 Bash 和 Node.js：

```bash
python3 scripts/build.py
bash -n dist/codex-codespace.sh
python3 -m unittest discover -s tests -v
```

产物为 `dist/codex-codespace.sh`，可复制到其他 Codespace 独立运行。也可指定输出位置：

```bash
python3 scripts/build.py /tmp/codex-codespace.sh
```

修改安装器或启动器源码后重新构建即可，不要直接修改生成的产物。

## 自动发布

分支推送、Pull Request 和手动触发 workflow 都会构建、验证并上传 `codex-codespace` artifact。推送任意 tag 后，构建验证通过才会自动创建同名 GitHub Release，并附带 `codex-codespace.sh` 和自动生成的发布说明。若 Release 已存在，则更新附件，不再因重复创建而失败。

在 GitHub 界面手动发布 Release（包括预发布，或将草稿发布）也会触发构建：检出该 Release 对应的 tag，验证通过后上传或替换同名脚本附件，保留已有标题和说明。tag 推送和手动发布同时触发时，同一 tag 的发布任务会串行执行。

需要补发已有版本时，在 Actions 中选择 `Build and release installer` → `Run workflow`，从默认分支运行并在 `tag` 输入已有版本号。workflow 会使用该 tag 的源码构建并创建或更新对应 Release；不填写 `tag` 时保持仅构建行为（从 tag 运行则仍会发布该 tag）。

提交并推送代码后，使用一个尚未发布的版本 tag，例如：

```bash
git tag v1.2
git push origin v1.2
```

只在本地创建 tag 不会触发 GitHub Actions，必须推送到 GitHub。发布任务使用内置的 `GITHUB_TOKEN`，不需要额外添加发布 Secret。仓库需要启用 GitHub Actions，并允许发布任务使用 `contents: write` 权限。

## Actions 依赖更新

Dependabot 每周检查 GitHub Actions 版本，并将更新合并到一个 PR（包括主版本更新）。`Build and release installer` 验证成功后，自动合并 workflow 会再次确认 PR 作者是 Dependabot、修改范围仅为 Actions 文件、当前提交仍是已验证的提交，再以 squash 方式合并。

自动合并使用内置 `GITHUB_TOKEN`，不需要 PAT 或开启仓库的 Allow auto-merge 设置；仓库规则仍然生效，不会绕过必需检查或审批。仓库须允许 squash merge，并允许 workflow 使用 `contents: write` 和 `pull-requests: write` 权限。两个 workflow 需先进入默认分支才能生效。

## 升级 Codex CLI

默认安装 npm `latest` 对应的版本。重跑安装器即可升级，也可指定版本：

```bash
bash .devcontainer/setup.sh
CODEX_VERSION=0.175.0 bash .devcontainer/setup.sh
```

## 默认运行设置

启动器信任 `/workspaces` 及其下的直接子项目目录，并设置 `approval_policy="never"` 和 `sandbox_mode="danger-full-access"`，依靠 Codespaces 容器提供隔离。需要工作区沙箱和按需审批时执行：

```bash
codex -s workspace-write -a on-request
```

Codex 中的 shell 继承启动环境，关闭默认的 Token/Secret 名称过滤，使 `GITHUB_TOKEN`、`GH_TOKEN`、Git 凭据和 SSH 相关变量可以正常用于 `git push`、`gh` 等命令。仅显式排除网关认证变量 `CODEX_GATEWAY_TOKEN`；`CODEX_CONF` 在启动器解析后移除。更新已有安装可在仓库中运行 `bash .devcontainer/setup.sh`，然后退出并重新启动 Codex。

镜像使用 `mcr.microsoft.com/devcontainers/universal:2`，无需构建自定义 Docker 镜像。若运行工作区沙箱时提示 landlock/seccomp 不可用，可在 `devcontainer.json` 中添加 `"runArgs": ["--security-opt", "seccomp=unconfined"]` 并重建容器。

## 排错

| 现象 | 处理 |
| --- | --- |
| 缺少配置且无法交互输入 | 设置 Codespaces Secret，或在终端手动运行安装器 |
| Secret 修改后未生效 | 停止并重新启动 Codespace |
| Token 校验失败 | 去除 `Bearer ` 前缀，检查内部空白字符 |
| URL 校验失败 | 使用 HTTPS API 根地址，不含接口路径、查询参数或凭据 |
| 找不到 Codex CLI | 检查安装日志，重跑安装器 |
| 401 / 403 | 检查 Token 是否有效、是否具有模型权限 |
| 404 且路径以 `/responses` 结尾 | 确认网关支持 Responses API |
