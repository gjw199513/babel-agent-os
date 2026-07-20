# 更新 Babel AgentOS

## 不要直接覆盖目录

不要把新版本的文件直接复制到旧目录。这样无法判断哪些文件来自新版本、哪些文件是本地修改，既会制造难以恢复的冲突，也容易漏掉删除文件、锁文件和升级说明。

请在 Git 克隆目录中执行升级助手。它以根发行版为唯一升级单元：API 和 UI 的源码快照随根仓库一起更新，而不是分别对嵌套目录执行 `git pull`。

## 常规升级

升级需要 Git；启动产品本身不需要预先安装 Git。

```bash
# macOS/Linux：只检查，不改文件
./scripts/update.sh --check

# macOS/Linux：应用安全更新
./scripts/update.sh --apply

# Windows PowerShell：只检查
powershell -ExecutionPolicy Bypass -File scripts/update.ps1

# Windows PowerShell：应用安全更新
powershell -ExecutionPolicy Bypass -File scripts/update.ps1 -Apply
```

下载自 GitHub 的普通克隆通常使用 `origin`；本项目维护工作区使用 `gitee`。脚本会自动选择 `origin`、`gitee` 或 `github` 中存在的第一个远端。需要指定镜像时可传入远端名称：

```bash
./scripts/update.sh --apply --remote github
./scripts/update.sh --apply --remote gitee
```

更新后运行 `start.command` 或 `start.cmd`。启动器会更新 Python 依赖；当前端锁文件发生变化时，也会重新安装前端依赖。

## 版本 tag

当发布者创建并推送 tag 后，可以只更新到一个明确的版本：

```bash
./scripts/update.sh --check --tag v0.1.0
./scripts/update.sh --apply --tag v0.1.0
```

tag 也必须是当前代码的快进后继。脚本不会为了回退或跨越分叉执行 `reset --hard`。要回退到旧版本，请新建一个目录重新克隆该 tag；这样本地数据和旧安装仍然完整可恢复。

## 本地改动或冲突时怎么办

脚本遇到下列情况会停止，且不会修改任何源码文件：

- 已跟踪文件有修改或暂存改动；
- 存在未忽略的新文件；
- 本地提交领先远端，或与远端历史分叉；
- 远端没有指定的分支或 tag。

这是设计行为，不是升级失败。按使用场景选择：

| 场景 | 推荐做法 |
| --- | --- |
| 只是修改了配置、数据库、上传文件 | 保留在 `.env`、`.runtime/`、`storage/` 等忽略目录，然后重新执行更新。 |
| 正在开发自己的功能 | 先提交到自己的分支；随后在该分支上手工 `git rebase <remote>/<branch>` 并解决有语义的冲突。 |
| 只是想使用官方新版本 | 保留当前目录作为备份，在新目录重新 `git clone` 并启动；不要覆盖旧目录。 |
| 需要回退 | 新目录克隆对应 tag；不要让升级脚本硬重置现有安装。 |

## 发布者约定

- 根仓库的 `VERSION` 是发行版版本标识；API `pyproject.toml` 与 UI `package.json` 必须与它一致。
- 先分别完成 API/UI 的功能提交，再把相同源码快照同步到根发行版，随后更新 `VERSION`、`CHANGELOG.md` 和 `docs/releases/`。
- 发布前执行里程碑中的检查清单，创建带注释的 `vX.Y.Z` tag，再将同一提交推送到 Gitee 和 GitHub。
- 不要把本地 `.env`、账号/数据库、上传文件、缓存、模型、日志或外部凭据纳入版本升级或公开发行。
