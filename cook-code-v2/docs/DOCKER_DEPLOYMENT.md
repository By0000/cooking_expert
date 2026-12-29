# Docker 部署说明（cook-code-v2）

本文说明如何把 cook-code-v2 以 Docker 单容器方式部署到烹饪服务器，包括首次部署、上线验收、日常运维、备份回滚和故障排查。部署配置与实测记录见：

- `Dockerfile`、`docker-compose.yml`、`.dockerignore`、`deploy/graph.toml`
- `deploy/snapshot.py`、`deploy/linux_seed.py`、`deploy/README.md`
- `docs/audit/V2-23_DOCKER_DEPLOY_DELIVERY.md`（2026-12-18 实际上线报告）

> 现状：服务已于 2026-12-18 在烹饪服务器 `47.116.18.11` 以 Rootless Docker 上线，容器 healthy，宿主仅发布 `18200` 端口。公网直连、域名/TLS/Nginx 反向代理、真实设备下发仍不在已验证范围内。

---

## 1. 部署概览

| 项目 | 取值 |
|---|---|
| 服务器账号 | `cookdev`（烹饪组，负责人马元凯） |
| 服务器地址 | `47.116.18.11:22` |
| 主机指纹（ED25519） | `SHA256:bAHKZdLIFcU7YoDvwNzoqJ66Il2sVtNd+XeqPz9JhMc` |
| 项目目录 | `/home/cookdev/projects/cook-code-v2` |
| 端口区间 | `18200–18299`（本系统固定用 `18200`） |
| 容器入口 | 宿主 `18200` → 容器 `8003` |
| Docker 环境 | Rootless Docker（`docker context show` = `rootless`），无 sudo |
| 镜像 | `cook-code-v2:deployment` |
| 容器名 | `cook-code-v2-app-1`（Compose 项目 `cook-code-v2`） |
| 数据目录 | 宿主 `storage/graph-demo` → 容器 `/app/var/graph-demo`（可写） |
| 密钥文件 | 宿主 `secrets.toml`（600）→ 容器 `/app/secrets.toml`（只读） |
| Neo4j | 不部署；容器内 `config/graph.toml` 由 `deploy/graph.toml` 只读覆盖，`uri = ""` |
| 进程模型 | 单 Uvicorn worker，单容器；禁止多 worker / 多副本 |

---

## 2. 部署架构

### 2.1 镜像构建（多阶段）

1. **前端阶段** `node:22-bookworm-slim`：复制 `frontend/package*.json`，执行 `npm ci`，再复制 `index.html`、`vite.config.js`、`src/`、`public/`，执行 `npm run build`。
2. **运行阶段** `python:3.12-slim`：读取 `pyproject.toml` 的 `project.dependencies` 安装运行依赖后删除临时 requirement 文件；复制 `src/`、`config/`、构建产物 `frontend/dist` 与 `frontend/public/videos` 到 `/app`；暴露 `8003`。

设计要点：

- **从源码运行**：设置 `PYTHONPATH=/app/src`，`COOKING_PROJECT_ROOT=/app`，不把项目 `pip install` 进 site-packages。否则 `ROOT = parents[3]` 会指向 site-packages，找不到 `config/`、`frontend/`、`var/`。
- **启动命令**显式指定 `--host 0.0.0.0 --port 8003 --workers 1`。源码默认仅监听 `127.0.0.1`，不改监听地址容器外无法访问。
- **单 worker 是硬约束**：应用使用进程内任务表、SSE 与 SQLite，多 worker 或多副本会破坏状态与并发写入。
- **不使用 `USER` 降权**：Rootless Docker 下容器内 root 已映射到宿主 `cookdev`，若在 Dockerfile 中切到普通用户，bind mount 写入会因 subuid 映射失败。
- 基础镜像标签固定为 `node:22-bookworm-slim`、`python:3.12-slim`，前端 lock 文件要求 Node 20.19+/22.12+。

### 2.2 运行时布局

| 宿主路径（相对项目目录） | 容器路径 | 模式 | 用途 |
|---|---|---|---|
| `./storage/graph-demo` | `/app/var/graph-demo` | 读写 | `registry.sqlite3` 与 `assets/` Blob |
| `./secrets.toml` | `/app/secrets.toml` | 只读 | LLM 等密钥 |
| `./deploy/graph.toml` | `/app/config/graph.toml` | 只读 | 部署专用图谱配置（`uri=""`） |

- Compose 中三个 bind mount 均设置 `create_host_path: false`：宿主文件/目录必须先存在，否则 `docker compose up` 直接失败，避免误建空目录或空文件。
- `restart: unless-stopped`，健康检查为 `GET http://127.0.0.1:8003/api/health` 并断言 `status == "ok"`（30s 间隔、10s 超时、20s 启动宽限、3 次重试）。
- `.dockerignore` 采用白名单：仅 `Dockerfile`、`.dockerignore`、`pyproject.toml`、`src/`、`config/`、`frontend/` 必要文件、`deploy/` 进入构建上下文；`.git`、`.venv`、`node_modules`、`dist`、`var`、`data`、`docs`、`tests`、`build`、`.tmp`、`.workbuddy`、`secrets*.toml`、`.env*`、私钥与缓存全部排除。

---

## 3. 前置条件

### 3.1 服务器

- 账号 `cookdev`，家目录 `/home/cookdev`，拥有 `~/projects` 使用权限。
- Rootless Docker 已启用且 `systemctl --user is-active docker` 为 `active`，`docker info` 的安全选项包含 `rootless`。
- `docker compose` 可用（实测 v5.8.0）。
- 宿主 `18200` 未被其他进程占用；`18200–18299` 为烹饪组分配区间，禁止改用其他组端口。
- 磁盘足够存放源码、约 250 MB 镜像与当前数据（快照 1584 个 Blob 约 60 MB）。

### 3.2 本机（开发电脑）

- Python 3.12（用于 `deploy/snapshot.py`、`deploy/linux_seed.py`）；项目工作树完整，包含未提交的当前改动（部署传的是工作树，不是仅 Git 跟踪文件）。
- 已有可登录 `cookdev` 的 SSH 私钥（本次实测为 `~/.ssh/id_ed25519`）。
- 已读取 `secrets.toml`（位于项目根，已被 `.gitignore` 忽略），**不要打印其内容、不要放进任何归档或镜像**。

### 3.3 主机指纹核验与固定 known_hosts（每次新机器/重装必做）

先获取主机公钥并人工核对指纹，再写入独立的 `known_hosts` 文件，后续所有 SSH/SCP 都带 `StrictHostKeyChecking=yes -o UserKnownHostsFile=<该文件>`：

```sh
mkdir -p .tmp/v2-23
ssh-keyscan -T 8 -t ed25519 47.116.18.11 > .tmp/v2-23/host_key.txt
ssh-keygen -lf .tmp/v2-23/host_key.txt
# 输出应为 SHA256:bAHKZdLIFcU7YoDvwNzoqJ66Il2sVtNd+XeqPz9JhMc
# 一致后写入独立 known_hosts（600）：
cp .tmp/v2-23/host_key.txt .tmp/v2-23/known_hosts_cookdev
chmod 600 .tmp/v2-23/known_hosts_cookdev
```

指纹不一致立即停止；不得关闭主机校验或跳过指纹核对。

---

## 4. 首次部署步骤

以下命令均在本机项目根（`D:/work/cook-code-v2`，Git Bash 环境）执行；`$KH` 代表上一步生成的已验证 `known_hosts` 文件路径。

先定义公共 SSH 选项（示例）：

```sh
SSH="ssh -i ~/.ssh/id_ed25519 -o BatchMode=yes -o IdentitiesOnly=yes \
  -o UserKnownHostsFile=.tmp/v2-23/known_hosts_cookdev -o StrictHostKeyChecking=yes"
```

### 4.1 服务器环境预检

```sh
$SSH cookdev@47.116.18.11 'set -e; echo "user=$(whoami) home=$HOME"; docker context show; systemctl --user is-active docker; docker info --format "{{json .SecurityOptions}}"; docker compose version; ss -ltn | grep -E ":182[0-9][0-9]" || echo "18200-18299 free"; ls -ld ~/projects ~/projects/cook-code-v2 2>&1 || true'
```

预期：`user=cookdev`、`home=/home/cookdev`、context 为 `rootless`、docker `active`、安全选项含 `rootless`、端口区间空闲、目录不存在或为空。

### 4.2 生成一致性快照并转为 Linux 路径

**只读**生产库生成一致性快照（输出必须是项目 `.tmp` 下的新目录）：

```sh
SNAP=.tmp/deploy-snapshot-live-$(date +%Y%m%d)
py deploy/snapshot.py --output "$SNAP"
py deploy/linux_seed.py "$SNAP"
```

- `snapshot.py`：用 SQLite backup API 在线备份 `var/graph-demo/registry.sqlite3`，复制 `assets/`，校验 `integrity_check=ok`、`foreign_key_check` 为空、每条 `blob_path` 对应 Blob 存在且在 `assets/` 内，并生成 `manifest.json`（表计数、Blob 的 SHA-256、数据库 SHA-256、菜谱清单）。
- `linux_seed.py`：**仅修改快照副本**中 `revisions` 与 `graph_projections` 的 `blob_path` 反斜杠为 `/`，逐条校验瘦身路径安全、Blob 存在且哈希与 manifest 一致；在 manifest 中记录 `linux_seed`、`original_database_sha256`、`database_sha256`、`normalized_blob_paths`。
- **禁止**对运行中的 `var/graph-demo` 执行 `linux_seed.py`；正常业务计数与 Blob 内容不发生改变。
- 记下 manifest 的表计数、Blob 数量与 `database_sha256`（Linux 便携种子哈希），用于上传输与验收。

> 参考值（2026-12-18 上线时快照）：`assets 1505 / revisions 1535 / generations 1326 / edges 153 / graph_projections 49 / refined_recipes 8 / execution_tasks 1 / recipe_identity_tags 1`，Blob 1584 个；便携种子数据库 SHA-256 `3f5792471f3a1d51be42e3fc15e1533b11cd768841446f810644b87417a10486`。每次部署以当日新生成清单为准。

### 4.3 上传源码（工作树，排除密钥与数据）

```sh
tar -czf - --exclude='__pycache__' --exclude='*.pyc' \
  Dockerfile .dockerignore docker-compose.yml pyproject.toml \
  src config frontend/package.json frontend/package-lock.json frontend/index.html \
  frontend/vite.config.js frontend/src frontend/public \
  deploy/graph.toml deploy/snapshot.py deploy/linux_seed.py deploy/README.md \
  | $SSH cookdev@47.116.18.11 'set -e; mkdir -p ~/projects/cook-code-v2; tar -xzf - -C ~/projects/cook-code-v2; cd ~/projects/cook-code-v2; echo "files=$(find . -type f | wc -l)"; ls -la'
```

说明：

- 显式列出路径，天然不含 `.git`、`.venv`、`node_modules`、`dist`、`var`、`.tmp`、`docs`、`tests`、`build`、`secrets.toml`、`.env` 等；包含当前**未提交**的源码与部署文件。
- 不要用仅 Git 跟踪文件的导出方式，否则会漏掉当前工作树改动。
- 上传为 tar over SSH，无需额外 SCP；若环境支持 `scp`，效果相同。

### 4.4 上传种子数据（仅首次）

先确认服务器尚无数据库，若已存在则**停止并人工评审**，禁止覆盖：

```sh
$SSH cookdev@47.116.18.11 'test ! -e ~/projects/cook-code-v2/storage/graph-demo/registry.sqlite3 && echo "no-db-ok" || { echo "EXISTING DB - STOP"; exit 3; }'
```

```sh
cd "$SNAP"
tar -czf - registry.sqlite3 assets \
  | $SSH 'set -e; mkdir -p ~/projects/cook-code-v2/storage/graph-demo; tar -xzf - -C ~/projects/cook-code-v2/storage/graph-demo; echo "blobs=$(find ~/projects/cook-code-v2/storage/graph-demo/assets -type f | wc -l)"; sha256sum ~/projects/cook-code-v2/storage/graph-demo/registry.sqlite3'
```

核对该 SHA-256 与 manifest 的 `database_sha256` 一致；把 `manifest.json` 作为部署记录保存到服务器（权限 600）：

```sh
$SSH cookdev@47.116.18.11 'umask 077; cat > ~/projects/cook-code-v2/deploy/deployment-manifest-v2-23.json' < manifest.json
```

只传 `registry.sqlite3` 与 `assets/`，**不要**传本机 `var` 下的备份目录或测试数据。

### 4.5 单独上传 `secrets.toml`

密钥只通过已验指纹的 SSH 标准输入传输，权限设为 `600`；若服务器已有同名文件，先保留并评审，不盲目覆盖：

```sh
$SSH cookdev@47.116.18.11 'set -e; test ! -e ~/projects/cook-code-v2/secrets.toml || { echo "secrets already exists"; exit 3; }; umask 077; cat > ~/projects/cook-code-v2/secrets.toml; chmod 600 ~/projects/cook-code-v2/secrets.toml' < secrets.toml
```

（`< secrets.toml` 把本机密钥经 SSH 标准输入写入；随后校验两端 SHA-256 一致，并确认权限 `600 cookdev:cookdev`。不要在命令行参数、日志或聊天中输出文件内容。）

### 4.6 构建并启动

```sh
$SSH cookdev@47.116.18.11 'set -e; cd ~/projects/cook-code-v2; docker compose config --quiet && echo compose-config-ok; docker compose up -d --build'
```

- 同一时间只允许一个构建任务，不要并发执行构建。
- 若基础镜像拉取失败（见第 9 节镜像源处理），可在拉取替代源后本地重新打标再执行 `up -d --build`。
- 启动后确认：

```sh
$SSH cookdev@47.116.18.11 'cd ~/projects/cook-code-v2; docker compose ps; docker compose logs --tail=100; curl -s http://127.0.0.1:18200/api/health; echo; docker compose exec -T app id'
```

预期：容器 `Up (healthy)`，日志出现单进程 `Uvicorn running on http://0.0.0.0:8003`，健康接口 `status=ok`。

---

## 5. 上线验收清单

以下项目须在服务器真实执行并记录结果；全部通过才算部署完成（不得用编译/生成设备文件作为探测，避免污染数据）。

| 验收项 | 方法与通过标准 |
|---|---|
| Compose 配置 | `docker compose config` 通过；单服务、单 worker、仅 `18200:8003`；`secrets` 与 `graph.toml` 为只读挂载 |
| 首页与静态资源 | `GET /` 返回 200 且 HTML 含页面标题；首页引用的 JS/CSS 均 200 |
| 视频资源 | 对 `/videos/*.mp4` 发 Range 请求返回 206 且 `video/mp4` |
| 健康接口 | `GET /api/health` 为 `status=ok`，`compiler/asset_store/devices/llm=REAL`，`neo4j=EXPERIMENTAL`、`neo4j_sync=offline` |
| Agent 健康 | `GET /api/agent/health`：`available=true`、`llm_configured=true`、`mode=llm`（配置被读取不等于实际调用模型成功） |
| 运行路径 | `GET /api/config/status`：`database=/app/var/graph-demo/registry.sqlite3`、`blobs=/app/var/graph-demo/assets`、`neo4j.configured=false` |
| 设备描述 | `GET /api/devices`：3 台设备 `adapter_available=true`（`dispatch_available=false`） |
| 菜谱列表 | `GET /api/recipes` 条数与种子清单一致（清单总数减去 `recipe_metadata.deleted_at` 非空的软删除菜谱） |
| 数据读取 | 抽样有效菜谱的详情、`/graph/layered`、`/graph.json`、`/process` 返回 200；6 道 legacy 菜谱的图谱接口返回 200（只读，不触发生成） |
| 数据库核对 | 服务器库各表计数逐项等于 manifest；`PRAGMA integrity_check=ok`、`PRAGMA foreign_key_check` 为空；`revisions` 与 `graph_projections` 的 `blob_path` 均可解析、无缺失 Blob、无反斜杠残留 |
| 写入探测 | 容器内 SQLite 执行 `BEGIN IMMEDIATE; CREATE TABLE _deploy_probe(x); ROLLBACK;`，回滚后表不存在；在 `assets/` 写入临时文件、读回并删除成功；新文件宿主归属 `cookdev` |
| 密钥隔离 | `docker run --rm --entrypoint sh cook-code-v2:deployment -c 'test ! -e /app/secrets.toml'` 通过；镜像内无 `secrets.toml`；宿主机密钥权限 `600` |
| 挂载与端口 | `docker inspect cook-code-v2-app-1` 三个挂载来源/目标/`RW` 正确；宿主无额外 `8003` 监听，仅 `18200` |
| 重启持久化 | 记录 DB 哈希与计数后执行 `docker compose restart`，重新 `healthy`，接口正常，计数与哈希不变（便携种子 SHA-256 保持不变），日志无 Traceback/ERROR |
| 隧道访问 | 本机建立 SSH 隧道后访问 `http://127.0.0.1:18200/` 返回 200、`/api/health` 为 ok；验证后关闭隧道 |
| 镜像内工具 | 镜像内 `/app/src`、`/app/config`、`/app/frontend/dist`、`/app/frontend/public/videos` 均存在 |

---

## 6. 访问方式

开发电脑执行（保持窗口不关）：

```sh
ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile=.tmp/v2-23/known_hosts_cookdev \
  -L 18200:127.0.0.1:18200 cookdev@47.116.18.11
```

（首次在陌生电脑连接，按第 3.3 节重新核对指纹后再使用该命令。）

浏览器打开：**http://127.0.0.1:18200/**

- 宿主机 `18200` 只绑定在服务器本机回环 + 隧道转发；公网直连 `http://47.116.18.11:18200/` 不在保证范围，也不建议为此调整防火墙。
- 若需要域名/TLS/Nginx 反向代理，须另行评估前端构建的 base 路径与代理头，当前镜像未针对子路径前缀配置。
- 本地 `127.0.0.1:8003` 是开发机本地开发服务，与服务器容器无关；服务器容器内部监听 `8003`，外部只看到 `18200`。

---

## 7. 日常运维

所有命令在服务器 `~/projects/cook-code-v2` 下执行。

### 7.1 查看状态与日志

```sh
docker compose ps
docker compose logs --tail=200
curl -s http://127.0.0.1:18200/api/health; echo
```

### 7.2 重启

```sh
docker compose restart
```

等待状态恢复 `healthy` 后再验证 `/api/health` 与数据可用。

### 7.3 更新版本（发布新代码）

1. 记录当前镜像 ID 并打回滚标签留档：

```sh
docker image inspect cook-code-v2:deployment --format '{{.Id}}'
docker tag cook-code-v2:deployment cook-code-v2:rollback-$(date +%Y%m%d%H%M)
```

2. 对在线 SQLite 做一致性备份并复制 `assets/`（见 7.4）。
3. 本机按 4.3 重新打包并上传当前工作树源码（不触碰 `storage/`、`secrets.toml`）。
4. 服务器重新构建启动并验收：

```sh
docker compose up -d --build
docker compose ps
docker compose logs --tail=100
```

> 若更新涉及数据库结构、种子数据或前端静态约定，先在隔离环境验证，再按约定窗口执行；**不要**用首次部署的种子步骤覆盖已有数据库。

### 7.4 备份（不停服）

在宿主侧用 SQLite 在线备份 API 读取运行库，并同步复制 `assets/`（备份目录不要放进 `storage/graph-demo`）：

```sh
cd ~/projects/cook-code-v2
TS=$(date +%Y%m%d-%H%M%S); mkdir -p ~/backups/$TS
python3 - "$TS" <<'PY'
import pathlib, sqlite3, sys
ts = sys.argv[1]
root = pathlib.Path.home() / "projects/cook-code-v2/storage/graph-demo"
out = pathlib.Path.home() / "backups" / ts
src = sqlite3.connect((root / "registry.sqlite3").as_uri() + "?mode=ro", uri=True)
dst = sqlite3.connect(out / "registry.sqlite3")
src.backup(dst)
dst.close(); src.close()
print("db backup ok", out)
PY
cp -a storage/graph-demo/assets ~/backups/$TS/assets
sha256sum ~/backups/$TS/registry.sqlite3
```

定期把备份目录同步到服务器之外的位置；备份包含业务数据，注意访问权限。

### 7.5 回滚

1. **先保留现状**：备份当前数据库、`assets/`、`secrets.toml`，不要直接覆盖较新的数据。
2. 代码/镜像问题：切回已记录的回滚镜像标签或指定镜像 ID，重启容器并验收；确认新版本是否改动过数据库结构。
3. 数据问题：停止服务后，用已验证兼容的备份恢复 `registry.sqlite3` 与 `assets/`，再启动并核对完整性。
4. 回滚属于维护窗口操作，避免并发写入。

### 7.6 停止 / 下线

```sh
docker compose down        # 停止并删除容器/网络，保留绑定数据
```

**禁止** `docker compose down -v`、`docker system prune -a --volumes`、`docker volume prune`，以及删除 `storage/graph-demo`、`secrets.toml`。如需释放旧镜像，仅清理确认无用的镜像标签，不动数据目录与正在使用的镜像。

---

## 8. 配置与挂载参考

### 8.1 容器环境变量

| 变量 | 值 | 作用 |
|---|---|---|
| `COOKING_PROJECT_ROOT` | `/app` | 项目根，用于解析 `config/`、`frontend/`、`var/` |
| `COOKING_SECRETS_FILE` | `/app/secrets.toml` | 密钥文件路径 |
| `PYTHONPATH` | `/app/src` | 直接从源码导入 `apps`、`cooking` |
| `PYTHONUNBUFFERED` | `1` | 日志实时输出 |
| `PYTHONDONTWRITEBYTECODE` | `1` | 不生成 `__pycache__` |

数据根目录默认由项目根推导为 `/app/var/graph-demo`，与 Compose 挂载一致；无需额外设置 `COOKING_DATA_ROOT`。

### 8.2 配置文件

- `config/llm.toml`：模型路由、模型名、base URL 等非敏感配置（在镜像内，随代码更新）。
- `secrets.toml`：只有密钥；必须放在服务器项目根并 `chmod 600`，通过只读 bind mount 注入，**绝不进入镜像、构建上下文、源码包、日志或 Git**。
- `config/graph.toml`（仓库原文件）：服务器上被 `deploy/graph.toml`（`uri = ""`、`username = "neo4j"`、`database = "neo4j"`）只读覆盖，因此容器内不连接 Neo4j。
- `.env.example` 仅列出当前代码消费的环境变量，不承诺额外的隐式别名。

### 8.3 版本与依赖

- 运行依赖来自 `pyproject.toml` 的 `project.dependencies`（`httpx`、`jsonschema`、`fastapi`、`uvicorn`、`pydantic`），构建时安装进镜像；`pytest`、`neo4j` 等可选依赖不安装。
- 2026-12-18 首版镜像实测主要版本：`fastapi 0.168.3`、`starlette 1.10.0`、`uvicorn 0.58.0`、`pydantic 2.14.4`、`pydantic-core 2.50.5`、`httpx 0.29.0`、`jsonschema 4.26.0`、`anyio 4.16.0`。
- 前端构建使用 `frontend/package-lock.json` 锁定的依赖，`npm ci && npm run build`。

---

## 9. 故障排查

| 现象 | 原因与处理 |
|---|---|
| `docker compose up -d --build` 拉取 `node:22-bookworm-slim` / `python:3.12-slim` 失败（服务器镜像加速返回 `not found` / 超时） | 不要修改 Docker daemon 配置。改从可用镜像站拉取同标签并本地重新打标后重试：`docker pull docker.m.daocloud.io/library/node:22-bookworm-slim && docker tag docker.m.daocloud.io/library/node:22-bookworm-slim node:22-bookworm-slim`（Python 同理），再执行 `docker compose up -d --build` |
| `docker compose up` 报 `bind source path does not exist` | Compose 设置 `create_host_path: false`，必须先创建 `storage/graph-demo` 并传入 `registry.sqlite3` 与 `assets/`，并准备 `secrets.toml`（600）与 `deploy/graph.toml` |
| 容器一直 `starting` / `unhealthy` | 先 `docker compose logs --tail=200` 看启动异常；检查 `COOKING_PROJECT_ROOT`、`PYTHONPATH` 是否为 `/app`、`/app/src`，健康接口是否返回 `status=ok`；健康检查有 20s 启动宽限，首次构建后稍等 |
| 页面打不开、连接被拒绝 | 服务器上先 `curl http://127.0.0.1:18200/` 排除应用问题；远程访问需保持 SSH 隧道；确认宿主 `18200` 有监听且非其他进程占用；端口区间仅限 `18200–18299`，不要改用其他组端口或改防火墙 |
| 页面能开但接口 404 / 静态资源 404 | 确认镜像确实由当前 Dockerfile 构建（前端 `npm run build` 成功、`/app/frontend/dist` 与 `/app/frontend/public/videos` 存在）；更新后需重新构建镜像，而不是只替换源码 |
| 报找不到 `config/`、`frontend/`、`var/` | 通常是项目被 `pip install` 到 site-packages 导致 `ROOT` 偏移；本项目镜像必须以 `PYTHONPATH=/app/src` 从源码运行 |
| SQLite 路径或 Blob 找不到 / 出现反斜杠路径 | 种子数据必须来自 Windows 本机；先 `snapshot.py` 再在快照副本上执行 `linux_seed.py`。禁止在运行库上执行归一化；也禁止手工只改库不改 Blob |
| `database is locked` / 数据不一致 / 任务状态异常 | 确认单 worker、单容器、单副本，且没有另一个 Compose 项目或本地进程同时打开同一 `storage/graph-demo`；不要直接对运行库做长时间独占操作 |
| 密钥相关报错（401/403/配置缺失） | 检查服务器 `secrets.toml` 是否存在、权限 `600`、与 `config/llm.toml` 的提供方/模型匹配；用 `docker compose exec -T app ls -l /app/secrets.toml` 验证只读挂载；不要打印密钥内容 |
| 写入探测文件属主不是 `cookdev` 或写入被拒 | Rootless Docker 下不要在 Dockerfile 或 Compose 中指定普通 `USER`；确认宿主机 `storage/graph-demo` 归属 `cookdev:cookdev` 且挂载 `RW=true` |
| 宿主机 `18200` 被占用 | 用 `ss -ltn` 确认占用进程，停止相应旧服务后再启动本容器；不要覆盖或改动其他组端口 |
| 执行 `docker compose config` 失败 | 检查服务器目录是否含完整部署文件、当前目录是否为项目根、Docker Compose 版本可用 |

---

## 10. 安全与约束

- 服务器操作限定在 `/home/cookdev/projects/cook-code-v2` 与 `~/backups`；**不使用 `sudo`**，不访问其他用户家目录，不修改 Docker daemon 配置、系统服务或防火墙。
- SSH 必须使用核验过的 `known_hosts` 与 `StrictHostKeyChecking=yes`；不要 `StrictHostKeyChecking=no`，不要上传私钥。
- `secrets.toml` 只经标准输入单独传输、权限 `600`、只读挂载；不进入 tar 包、镜像、日志、报告或 Git（已被 `.gitignore` 与 `.dockerignore` 双重排除）。
- 禁止 `docker compose down -v`、`docker system prune -a --volumes`、`docker volume prune`、删除数据目录；备份先于任何迁移/升级。
- 单 worker、单副本是架构约束；不要通过 `--workers` 或增加副本做“扩容”。
- 不部署 Neo4j/Redis；容器内图谱配置固定为离线 `uri=""`。
- 上线验收不得使用编译或生成设备执行文件作为写入探测；仅使用临时文件与回滚 SQL。

---

## 11. 已知边界（NOT VERIFIED）

- 公网直接访问 `http://47.116.18.11:18200/`、安全组放行、域名、HTTPS/TLS、Nginx 反向代理（未配置）。
- 真实浏览器内的完整点击交互验收（接口与页面资源已实测 200）。
- 外部 LLM 的真实网络请求（健康检查读取到配置为 `llm` 模式，不等于实际请求通过）。
- 真实设备联调、下发与外部标识解析服务器同步。
- 服务器重启后 Rootless Docker 用户服务的自启（由服务器管理员保障）。
- 服务器侧代码更新后的回归测试；部署环境不包含 `tests/`，测试仍在本机执行。

---

## 12. 关联记录

- 上线实测细节、镜像与种子哈希、验收逐项输出：`docs/audit/V2-23_DOCKER_DEPLOY_DELIVERY.md` 第 8 节。
- 部署操作备忘：`deploy/README.md`。
- 本地开发与非 Docker 启动方式：`README.md`。
