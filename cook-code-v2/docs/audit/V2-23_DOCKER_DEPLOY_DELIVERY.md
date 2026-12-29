# V2-23 Docker 部署准备与阻断记录

日期：2026-12-18。**最终结论：DEPLOYED / SUCCESS。** Codex 阶段（截至北京时间 05:05）完成部署文件与本地数据准备但被沙箱阻断（PARTIAL / BLOCKED）；随后经用户授权，由 AI 在可访问 SSH 与 Docker 的执行环境完成服务器上传、构建、上线与验收，实际结果见第 8 节。以下第 1–7 节保留 Codex 阶段的原始记录。

HEAD 保持 `1091c969e5bc7dc20373fd831ea499123c6be8d9`，未提交 Git。Codex 阶段未修改业务代码、前端、既有配置、依赖声明、脚本或测试；本机 8003 未操作。

## 1. 目标服务器与实际连接状态

目标为 `cookdev@47.116.18.11`，目录 `/home/cookdev/projects/cook-code-v2`，Rootless Docker，仅宿主 18200。Compose 项目名 cook-code-v2，镜像 cook-code-v2:deployment，服务 app，默认容器名 cook-code-v2-app-1；这些是配置目标，不是已创建的远程资源。

服务器操作被当前执行环境阻断：Get-Command 显示 ssh/scp 分别指向 `C:/Users/user/.sbx-denybin/ssh.bat` 和 scp.bat；该路径为沙箱禁用入口。调用 ssh -V 和带 BatchMode/StrictHostKeyChecking=yes 的 SSH 命令仅输出禁用批处理文本，没有建立连接。未尝试用绝对路径另找 SSH 二进制、第三方网络库或其他方式绕过策略。

ssh-keyscan 能取得服务器 SSH banner `OpenSSH_9.6p1 Ubuntu-3ubuntu13.20`，但随后报 `choose_kex: unsupported KEX method sntrup761x25519-sha512@openssh.com`，没有获得可校验的 ED25519 公钥。要求的指纹 `SHA256:bAHKZdLIFcU7YoDvwNzoqJ66Il2sVtNd+XeqPz9JhMc` **NOT VERIFIED**；banner 可达不能代替指纹验证。未写 known_hosts、未关闭严格检查、未使用 accept-new。

没有上传代码、业务数据、密钥或私钥，没有在服务器创建目录、容器或镜像。服务器 whoami/pwd/rootless/用户 Docker 状态/Compose 版本/18200 是否空闲均 NOT VERIFIED；用户指令中已有核对结论未冒充本轮验证结果。

本机 Docker CLI 存在，但 docker info 返回 `permission denied while trying to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine`。未调整 Docker Desktop、服务或权限，未进行本地镜像构建/容器冒烟。

## 2. 新增部署文件

- `Dockerfile`：Node 22 bookworm-slim 前端阶段，npm ci + npm run build；Python 3.12-slim 运行阶段，只安装 pyproject.toml 的运行依赖。显式 COPY 源码/配置/构建结果/视频白名单，不 COPY . .，不 pip install 项目。
- `.dockerignore`：默认拒绝全部，仅放行所需源码/配置/前端输入；再次拒绝 secrets、.env、私钥模式、Git、虚拟环境、运行数据、缓存、测试、文档、node_modules/dist 等。
- `docker-compose.yml`：单 app、18200:8003、unless-stopped；三处 bind mount，secrets/部署 graph 配置只读，禁止自动创建缺失源路径。Python 标准库健康检查，20 秒启动宽限。
- `deploy/graph.toml`：空 uri、无密码，挂载覆盖容器配置，不改本机 config/graph.toml。
- `deploy/snapshot.py`：只读 SQLite 在线备份、复制 Blob、完整性/外键/引用文件检查，输出清单和逐文件哈希。
- `deploy/linux_seed.py`：只在部署快照副本中转换 Windows blob_path 分隔符，保留原始库哈希和转换记录。
- `deploy/README.md`：可信主机校验、传输、构建、验收、持久化、更新/停止/备份/恢复操作说明。
- 本报告。

运行源码为 `/app/src/apps/api/main.py`，WORKDIR=/app，COOKING_PROJECT_ROOT=/app、PYTHONPATH=/app/src，保持应用原根目录解析。入口为 `python -m uvicorn apps.api.main:app --host 0.0.0.0 --port 8003 --workers 1`，不允许多 worker/副本。

不声明 USER：Rootless Docker 中容器 root 对应宿主 cookdev，保证绑定目录可写，不使用 privileged 或额外服务。frontend/public/videos 两个 MP4 显式复制到运行镜像；不依赖 dist/videos。镜像不包含 secrets.toml，配置将由只读挂载提供；镜像层实际验证仍待构建。

## 3. 数据快照

执行 `py -3.12 deploy/snapshot.py --output .tmp/deploy-snapshot`，时间 `2026-12-17T20:58:27.201141+00:00`（北京时间 12-18 04:58:27）。快照只包含 registry.sqlite3、assets 和部署清单，不复制本机 var/backups/migration/测试库。

| 表/文件 | 数量 |
|---|---:|
| assets | 1505 |
| revisions | 1535 |
| generations | 1326 |
| edges | 153 |
| graph_projections | 49 |
| refined_recipes | 8 |
| execution_tasks / events | 1 / 4 |
| recipe_identity_tags | 1 |
| recipe_metadata | 2 |
| generation_attempts | 4 |
| reviews / review_events / video_recipe_link | 0 / 0 / 0 |
| Blob 文件 | 1584 |
| 可查询主 Recipe ID | 267 |

原始快照 DB SHA-256：`7f64c85037e7fcc029046e7fe53a775e82a9c9d342a5ece3e47a869d28363d93`。

数据库与 Blob 总大小 59,776,196 bytes（不含随后写入的 manifest）。PRAGMA integrity_check=ok、foreign_key_check=[]，1535 条版本引用均找到 Blob。

### Linux 路径兼容

发现生产 revisions.blob_path 和 graph_projections.blob_path 保存 Windows 反斜杠，而运行代码用 Path / blob_path 直接访问，Linux 会把反斜杠作为文件名。为避免空部署或查询失败，执行 `py -3.12 deploy/linux_seed.py .tmp/deploy-snapshot`，只在部署副本中更新路径分隔符：revisions 1535 处、graph_projections 49 处。

便携种子 DB SHA-256：`3f5792471f3a1d51be42e3fc15e1533b11cd768841446f810644b87417a10486`。

逐表逐行比较，仅上述 blob_path 不同，所有业务字段、provenance、content_hash、gen_key、编号、Blob 内容和计数不变。全部 1584 个 Blob 哈希与本机源文件一致。便携快照抽样 valid 冬笋炒肉丝及 legacy 宫保鸡丁图谱读取通过。未对生产文件或业务代码做路径替换。

当前种子在 `.tmp/deploy-snapshot` 保留，原因是传输尚未完成；不能声称“上传完成已清理”。重启部署前应使用新快照，避免遗漏本机之后的正常业务写入。完成传输并核对后只清理该精确目录，不清理其他 .tmp 内容。清单和本地验证记录位于 `.tmp/v2-23/`。

## 4. 本地验证

| 项目 | 结果 |
|---|---|
| docker compose config / --quiet | PASS，CLI 静态解析成功，无需 daemon |
| Compose 单服务、18200:8003、单 worker | PASS，解析 JSON 后断言 |
| 数据/密钥/graph 挂载 | PASS，后两者 read_only=true |
| 部署 graph uri 为空 | PASS |
| Git secrets 忽略 | PASS，git check-ignore secrets.toml 命中，git status 不出现该文件 |
| 源码既有未提交 diff | PASS，本轮开始 diff 与结束完全相同 |
| 数据快照完整性及路径转换 | PASS，本地静态/业务函数验证 |
| 本机 Docker 构建与容器冒烟 | BLOCKED，daemon API 权限拒绝 |
| git diff --check | PASS |

记录 `.tmp/v2-23/snapshot-summary.json`、`.tmp/v2-23/linux-seed-summary.json`、`.tmp/v2-23/compose-config.json`、`.tmp/v2-23/local-validation.json`、`.tmp/v2-23/protection-result.json`。

生产库始终用 mode=ro 连接，没有用 Repository 初始化生产；只在快照调用 Repository 做读取。本机全部生产业务行与快照副本（除副本分隔符转换）一致，全部 Blob 摘要一致，未主动写生产。未在备份前另存 live DB 文件哈希，因此“本机 live DB 前后字节完全相同”NOT VERIFIED；SQLite backup 文件的哈希不能直接视为 live DB 哈希，备份可能重排物理页。结束时 live DB 哈希记录于 protection-result.json。

## 5. 服务器验收矩阵

以下均未实际执行，不能标记通过：

| 服务器验收 | 状态/原因 |
|---|---|
| 指纹确认、固定 UserKnownHostsFile | BLOCKED，keyscan KEX 错误且 SSH 被禁用 |
| cookdev/rootless/用户 Docker active/18200 空闲 | NOT VERIFIED，无法 SSH |
| 源码、种子与独立密钥上传及 600 权限 | NOT VERIFIED，未上传 |
| 远程 docker compose config / up -d --build | NOT VERIFIED，未构建 |
| 容器 healthy、日志无异常、单 worker | NOT VERIFIED，无容器 |
| 入口 HEAD/GET 200、JS/CSS、视频 200/206 | NOT VERIFIED，未上线 |
| health REAL、LLM 配置、Neo4j offline | NOT VERIFIED，未运行服务器应用 |
| config 路径及 3 台设备能力 | NOT VERIFIED |
| Recipe 列表/valid 与 legacy 图谱/工艺读取 | NOT VERIFIED，只有本地快照抽样 |
| 服务器 DB 完整性/计数及临时写探测回滚 | NOT VERIFIED |
| 宿主归属 cookdev、只读挂载与镜像无密钥 | NOT VERIFIED，仅配置已核对 |
| 只发布 18200、无额外宿主 8003 监听 | NOT VERIFIED，仅 Compose 配置已核对 |
| compose restart 后健康/数据持久 | NOT VERIFIED |

未使用 sudo、未访问其他用户 Home、未改 rootless 数据目录、未修改防火墙或系统服务，未执行 down -v 或任何 prune。

## 6. 访问与后续操作

当前没有已上线地址。完成真实部署和健康检查后，可使用：

```sh
ssh -L 18200:127.0.0.1:18200 cookdev@47.116.18.11
```

先按要求核对并固定主机公钥，连接时严格验证；如果使用独立 known_hosts，附加 `-o StrictHostKeyChecking=yes -o UserKnownHostsFile=<已验证公钥文件>`。浏览器访问 `http://127.0.0.1:18200/`。公网 `http://47.116.18.11:18200/` 不在保证范围，不通过改防火墙或其他组端口解决。

需要在允许 SSH/SCP 和可信主机核验的执行环境中继续：核验主机、环境和端口，上传当前源码及新鲜便携种子，独立传 secrets，确认 600 权限，再运行 compose config/up 和第 5 节所有验收。服务器若已有数据库必须停止，不覆盖。密钥不进归档、构建上下文、镜像、日志或 Git；私钥留在本机。

日常更新用 `docker compose up -d --build`，日志用 `docker compose logs --tail=200`，停止用 `docker compose down` 保留绑定数据。更新前在线备份 SQLite 和 assets、记录镜像 ID，回滚前保留现有数据并确认兼容性。禁止 down -v、prune -a --volumes、volume prune 或未备份删除数据目录。完整操作见 deploy/README.md。

## 7. 未验证与边界

真实浏览器点击、公网安全组、域名/TLS/Nginx、真实设备下发、外部 LLM 实际请求、宿主重启后 Rootless Docker 自启均 NOT VERIFIED。模型配置被读取不等于模型网络调用通过。没有部署 Neo4j/Redis；路径前缀反向代理需另评估 Vite base。

镜像基础标签与 Python 运行依赖仍按任务推荐版本/项目约束获取，尚未实构建，未记录可部署镜像 ID 或依赖解析结果，不能声称已得到可运行镜像。后续可在首个成功构建后记录 digest 与实际依赖版本。

## 8. 直接上线执行结果（2026-12-18 05:25–06:10 GMT+8，用户授权 AI 执行）

### 8.1 执行方式与安全边界

- Codex 受限沙箱无法使用 ssh/scp 且无法访问 Docker daemon；用户明确授权由 AI 直接完成上线，无需再经 Codex。
- 主机指纹核验：`ssh-keyscan -t ed25519 47.116.18.11` 获取公钥并计算 SHA256 为 `bAHKZdLIFcU7YoDvwNzoqJ66Il2sVtNd+XeqPz9JhMc`，与文档完全一致后写入独立 `known_hosts` 文件；全部 SSH 命令使用 `-i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes -o UserKnownHostsFile=... -o StrictHostKeyChecking=yes`，未关闭主机校验，未上传私钥。
- 服务器环境复核通过：`whoami=cookdev`、`pwd=/home/cookdev`、`docker context=rootless`、`systemctl --user is-active docker=active`、安全选项含 `rootless`、Compose `v5.8.0`、`18200–18299` 空闲、无既有项目目录与容器；未使用 sudo、未读取其他 Home、未修改 Docker daemon 配置。
- 只操作 `/home/cookdev/projects/cook-code-v2`；本机生产数据、本机 8003、仓库源码与密钥未被修改或提交。

### 8.2 上传与种子数据

- 当前工作树经 tar over SSH 上传至 `/home/cookdev/projects/cook-code-v2`（222 个文件，包含未提交的当前源码与部署文件；排除 `.git/.venv/node_modules/dist/var/.tmp/docs/tests/build/缓存/密钥`）。
- 上线前重新生成新鲜一致性快照（`2026-12-17T21:25:37Z`，北京时间 05:25:37），与 Codex 快照计数及哈希一致：
  - assets 1505 / revisions 1535 / generations 1326 / edges 153 / graph_projections 49 / refined_recipes 8 / execution_tasks 1 / recipe_identity_tags 1，Blob 1584，共 59,776,196 字节（服务器落盘约 67M）。
  - 原始备份 DB SHA256 `7f64c85037e7fcc029046e7fe53a775e82a9c9d342a5ece3e47a869d28363d93`；Linux 便携种子 DB SHA256 `3f5792471f3a1d51be42e3fc15e1533b11cd768841446f810644b87417a10486`（revisions 1535、graph_projections 49 处 `blob_path` 分隔符转 `/`，其余业务行语义 0 差异、1584 Blob 哈希全匹配）。
- 服务器 `storage/graph-demo/registry.sqlite3` SHA256 与便携种子一致；`assets` 文件 1584 个；清单保存在服务器 `deploy/deployment-manifest-v2-23.json`（600）。本地两个临时快照目录 `.tmp/deploy-snapshot-live-20261218`、`.tmp/deploy-snapshot` 已在传输与校验完成后清理。
- `secrets.toml` 单独通过 SSH 标准输入上传（未进入归档/构建上下文/镜像），服务器权限 `600 cookdev:cookdev`，SHA256 与本机一致；内容未在任何输出或报告中出现。

### 8.3 服务器构建与运行

- `docker compose config --quiet` 通过。
- 首次 `docker compose up -d --build` 发现服务器已配置的阿里云 Docker mirror 对 `node:22-bookworm-slim`、`python:3.12-slim` 返回 `not found`。未修改 Docker daemon 配置；从 `docker.m.daocloud.io/library/` 拉取同标签基础镜像并本地 `docker tag` 为 `node:22-bookworm-slim`、`python:3.12-slim` 后重试构建成功：
  - node 镜像 digest `sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070`
  - python 镜像 digest `sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016`
- 最终镜像：`cook-code-v2:deployment`，Image ID `sha256:c84b588e2087fffc9916b2aebb153036c224b78ddbd91bdf2f33c627cd63f83d`，大小 246,675,813 字节。
- 构建日志确认 Python 运行依赖实际安装版本：`fastapi 0.168.3`、`starlette 1.10.0`、`uvicorn 0.58.0`、`pydantic 2.14.4`、`pydantic-core 2.50.5`、`httpx 0.29.0`、`jsonschema 4.26.0`、`anyio 4.16.0` 等；前端 `npm ci && npm run build` 成功，产物入口 `index-CxQ-ZWmo.js`、`index-A91PlK-d.css`。
- 容器 `cook-code-v2-app-1`：`Up (healthy)`，`restart: unless-stopped`，Uvicorn 单进程（日志 `Started server process [1]`，`Uvicorn running on http://0.0.0.0:8003`），`RestartCount=0`。
- 宿主监听仅有 `18200`（IPv4/IPv6），未新增宿主机 8003 监听。挂载核对：
  - `storage/graph-demo -> /app/var/graph-demo`（rw，宿主归属 `cookdev:cookdev`）
  - `secrets.toml -> /app/secrets.toml`（ro）
  - `deploy/graph.toml -> /app/config/graph.toml`（ro）
- 裸镜像运行检查：镜像内不存在 `/app/secrets.toml`；`/app/src`、`/app/config`、`/app/frontend/dist`、`/app/frontend/public/videos` 均存在。

### 8.4 验收结果（全部已实际执行）

| 验收项 | 实测结果 |
|---|---|
| `GET /` | 200，HTML 含“智能烹饪专家系统” |
| 首页 JS/CSS | `/assets/index-CxQ-ZWmo.js` 200、`/assets/index-A91PlK-d.css` 200 |
| 视频 | `/videos/kung-pao-chicken.mp4`、`/videos/tomato-eggs.mp4` Range 请求 206，`video/mp4` |
| `/api/health` | `status=ok`，`compiler/asset_store/devices/llm=REAL`，`neo4j=EXPERIMENTAL`，`neo4j_sync=offline` |
| `/api/agent/health` | `available=true`，`llm_configured=true`，`mode=llm` |
| `/api/config/status` | `database=/app/var/graph-demo/registry.sqlite3`，`blobs=/app/var/graph-demo/assets`，`neo4j.configured=false` |
| `/api/devices` | 3 台设备均 `adapter_available=true`、`dispatch_available=false` |
| `/api/recipes` | 265 条 = 清单 267 条减去 2 条已软删除记录（`dish_运行验收专用20261217清炒西葫芦`、`recipe-青椒炒肉丝-1794665913035`，`recipe_metadata.deleted_at` 非空），无缺失 |
| 有效菜谱读取 | `dish_冬笋炒肉丝`：`/api/recipes/{id}`、`/graph/layered`、`/graph.json`、`/process` 均 200 |
| 6 道 legacy 图谱 | `dish_宫保鸡丁`、`dish_番茄炒鸡蛋`、`dish_联调验证鸡肉土豆炖菜20261028B`、`dish_西红柿炒鸡蛋`、`dish_酸辣土豆丝`、`dish_青椒炒肉丝` 的 `/graph/layered` 与 `/graph.json` 均 200 |
| 服务器 DB | 计数与清单逐表一致；`integrity_check=ok`；`foreign_key_check=[]`；revisions 1535 + graph_projections 49 共 1584 条 `blob_path` 路径均可解析，Blob 文件 1584 个无缺失，`blob_path` 反斜杠 0 处 |
| 可写探测 | 容器内 SQLite `BEGIN IMMEDIATE; CREATE TABLE _deploy_probe(x); ROLLBACK;` 后探测表不存在（0）；`assets` 临时文件写入/读取/删除成功；宿主新文件归属 `cookdev` |
| 重启持久化 | `docker compose restart` 后重新 `healthy`，`/` 200、`/api/health` ok、`/api/recipes` 265、DB 计数不变、DB SHA256 仍为便携种子 `3f579247...`，日志无 Traceback/ERROR/Exception |
| SSH 隧道 | 开发机 `ssh -L 18200:127.0.0.1:18200 cookdev@47.116.18.11` 转发后本地 `http://127.0.0.1:18200/` 返回 200、`/api/health` ok；验证后隧道已关闭，本机 18200 已释放 |
| Git/本机保护 | `git diff --check` 通过；未提交 Git；本机 8003 未操作；本机生产数据未写入；仅新增部署文件、报告与本轮记忆日志 |

### 8.5 当前访问方式与后续

- 服务器已上线且健康：`cookdev@47.116.18.11`，Rootless Docker Compose 项目 `cook-code-v2`，容器 `cook-code-v2-app-1`，宿主端口 `18200`。
- 开发电脑访问：

```sh
ssh -L 18200:127.0.0.1:18200 cookdev@47.116.18.11
```

  然后浏览器打开 `http://127.0.0.1:18200/`。（首次连接仍需按文档确认 ED25519 指纹 `SHA256:bAHKZdLIFcU7YoDvwNzoqJ66Il2sVtNd+XeqPz9JhMc`；如使用已验证 known_hosts 文件，可附加 `-o StrictHostKeyChecking=yes -o UserKnownHostsFile=<path>`。）
- 日常操作在服务器项目目录：更新 `docker compose up -d --build`；日志 `docker compose logs --tail=200`；停止 `docker compose down`（保留数据）；禁止 `down -v`、`prune -a --volumes`、删除数据目录。
- 仍为 NOT VERIFIED 的范围：真实浏览器点击交互、公网安全组直连 `47.116.18.11:18200`、域名/TLS/Nginx 反向代理、外部 LLM 实际请求、真实设备下发、宿主重启后 rootless Docker 自启（由服务器管理员保障）。
