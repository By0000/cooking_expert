# 把本项目上传到 GitHub（只传代码与 schema，不传 data）

本教程针对 `D:/work/cooking-code` 的当前实际状态编写，命令以 **PowerShell** 为主（与项目 README 一致），Git 命令本身在 Git Bash / macOS / Linux 下通用。

---

## 0. 先看结论：当前仓库状态

我已经检查过你的项目，现状如下：

| 项目 | 当前状态 |
| --- | --- |
| Git 仓库 | **已初始化**（根目录存在 `.git`），位于 `master` 分支 |
| 提交记录 | **无任何提交**（No commits yet） |
| 远程仓库 | **未配置** |
| Git 用户 | 已配置 `By0000 <2217659849@qq.com>`，无需重复设置 |
| 现有 `.gitignore` | 只有 Python 缓存/虚拟环境/`.env`/IDE 等基础规则，**不够用** |

所以你要做的核心是 4 件事：**补全 .gitignore → 本地提交 → 在 GitHub 建空仓库 → 推送**。

---

## 1. 关键前提：搞清楚什么会被上传

### 1.1 你的 `data` 分散在 5 个地方

```
./data                                          (217 个文件)
./20260707-cooking-v3/Auto_Recipe/data          (106 个文件)
./20260707-cooking-v3/data                      (空目录)
./cooking-process/data                          (632 个文件)
./cooking-process/backend/services/instruct/data (7 个文件)
```

好消息：Git 的 `data/` 忽略规则会匹配**任意层级**名为 `data` 的目录，所以一条规则就能全部覆盖。

### 1.2 你的 schema 文件（要保留，都不在 data 里，安全）

```
20260707-cooking-v3/Auto_Recipe/validation/schema.py
20260707-cooking-v3/function/recipe_extraction_schema.json
20260707-cooking-v3/function/schema/recipe.schema-md.json
20260707-cooking-v3/function/20261030-马元凯/function_interface_schema.json
cooking-process/backend/services/recipe/SCHEMA.md
```

### 1.3 ⚠️ 最高优先级风险：真实密钥文件

`CulinaryMaster/local-secrets.json` **当前真实存在**，里面放着 DeepSeek API Key 和 Neo4j 密码（项目 README 里明确写了）。现有 `.gitignore` **没有忽略它**。

> 一旦把它提交并 push 到 GitHub（哪怕是私有仓库），密钥就可能泄露并被机器人扫描盗用。**务必先按第 2 节把它加进 `.gitignore`，再做任何 add/commit。**
>
> 当前仓库还没有任何提交，所以现在处理是安全的——密钥从未进入过 git 历史。

---

## 2. 第一步：补全 `.gitignore`

打开根目录的 `.gitignore`，用下面这个针对本项目定制的版本**整体替换**原有内容。

```gitignore
# ========== 1. 敏感信息与密钥（最高优先级）==========
.env
.env.*
!.env.example
CulinaryMaster/local-secrets.json
*secrets.json
!*secrets.example.json

# ========== 2. 数据目录（核心需求：不上传任何 data）==========
# 没有前导斜杠 = 匹配任意层级的 data 目录
data/

# ========== 3. Python ==========
__pycache__/
*.py[cod]
*$py.class
.venv/
venv/
env/
*.egg-info/
.pytest_cache/
.mypy_cache/
.ruff_cache/

# ========== 4. 前端 Node / 构建产物 ==========
node_modules/
dist/
build/
*.local
npm-debug.log*
yarn-error.log*

# ========== 5. 日志与数据库 ==========
*.log
*.db
*.sqlite
*.sqlite3

# ========== 6. IDE / 操作系统 ==========
.idea/
.vscode/
.DS_Store
Thumbs.db
desktop.ini

# ========== 7. 本项目工作区临时/备份目录 ==========
.workbuddy/
.home-width-backup/
.pdf_tmp_midea/
```

### 规则要点解释

- **`data/`** —— 结尾斜杠表示只匹配目录；没有开头斜杠表示在任意层级匹配。这正是你要的：5 处 data 目录一次全覆盖。
- **`CulinaryMaster/local-secrets.json`** —— 精确匹配该密钥文件。额外加的 `*secrets.json` 是兜底，防止以后在别处再建同类文件；`!*secrets.example.json` 确保模板示例文件仍可上传。
- **`node_modules/`、`dist/`** —— `CulinaryMaster` 下有 5000+ 个文件，绝大部分是依赖和构建产物，绝对不能提交（体积巨大且可由 `npm install` 重建）。
- **`.workbuddy/`** —— 工作区自身的元数据，不属于项目代码（这里只是忽略，不会删除该文件夹）。
- 原有的 Python、`.env`、IDE 规则我都保留了，并做了补全。

### 改完后立即验证（很重要）

在项目根目录执行：

```powershell
# 验证 data 确实被忽略
git check-ignore -v data/input/自动化测试_番茄鸡蛋.txt
git check-ignore -v cooking-process/data/任意文件.json

# 验证密钥确实被忽略
git check-ignore -v CulinaryMaster/local-secrets.json

# 验证 schema 没有被误伤（这条应该【没有】输出）
git check-ignore -v 20260707-cooking-v3/function/recipe_extraction_schema.json
```

前三条应输出命中的忽略规则（说明生效）；最后一条应**无输出**（说明 schema 会被正常上传）。

---

## 3. 第二步：本地提交

### 3.1 先预览将要提交什么

```powershell
Set-Location "D:\work\cooking-code"
git status
```

如果 `data`、`node_modules`、`local-secrets.json` 还出现在列表里，说明 `.gitignore` 没写对，回去检查。

更直观地列出将被追踪的文件：

```powershell
git add -A
git status --short
git ls-files | Measure-Object    # 统计将要提交的文件总数
```

> 提示：`git add -A` 只是把文件放入暂存区，还没提交，也没上传。如果发现漏网之鱼，用 `git reset` 撤回即可。

### 3.2 提交

```powershell
git commit -m "Initial commit: recipe processing platform code and schemas"
```

如果想把后续操作拆成多次提交，也可以分目录提交，例如：

```powershell
git add CulinaryMaster
git commit -m "Add frontend: CulinaryMaster React app"

git add 20260707-cooking-v3 cooking-process
git commit -m "Add backend services and recipe function schemas"

git add README.md API说明.md 系统功能文档.md prompt 工作记录 菜谱执行函数整理
git commit -m "Add project docs and prompts"
```

---

## 4. 第三步：在 GitHub 网页上新建仓库

1. 打开 <https://github.com/new>，登录你的账号。
2. 填写 Repository name，例如 `cooking-code`（**建议用英文**，避免中文路径带来编码麻烦）。
3. Description 可选，例如 `菜谱处理平台：视频转菜谱、工艺图谱与服务`。
4. 选择 **Private（私有）** 或 **Public（公开）**。含项目资料和潜在敏感信息的，建议先选 Private。
5. **重要：下面三个初始化选项全部不要勾选**——不要 Add a README、不要 Add .gitignore、不要 Choose a license。因为本地已经有这些文件，勾选会造成冲突。
6. 点击 **Create repository**。
7. 创建完成后，GitHub 会显示一段 "Push an existing repository" 的命令，就是下一步要用的。仓库地址形如：

```
https://github.com/你的用户名/cooking-code.git
```

---

## 5. 第四步：关联远程仓库并推送

在 PowerShell 中执行（把地址换成你自己的）：

```powershell
Set-Location "D:\work\cooking-code"

# 关联远程仓库（origin 是习惯性命名）
git remote add origin https://github.com/你的用户名/cooking-code.git

# 确认关联成功
git remote -v

# 推送到 GitHub（-u 会记住 upstream，以后直接 git push 即可）
git branch -M main
git push -u origin main
```

> 说明：GitHub 现在新建仓库的默认分支通常是 `main`，而本地是 `master`。上面 `git branch -M main` 把本地分支重命名为 `main` 以保持一致。如果你想保留 `master`，就跳过这一步，最后用 `git push -u origin master`。

### 关于登录认证

现在 GitHub 已不再支持用账号密码推送。如果弹出认证：

- **推荐**：安装 [GitHub CLI](https://cli.github.com/)，执行 `gh auth login` 按提示完成浏览器登录，之后 `git push` 会自动走认证。
- 或在 GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic) 生成带 `repo` 权限的 token，在提示输入密码时粘贴 token（**token 只显示一次，妥善保存**）。

---

## 6. 推完之后：务必逐项核对

到 GitHub 仓库页面检查：

- [ ] 搜索 `data`，确认没有任何 data 目录被传上去。
- [ ] 确认 `local-secrets.json` **不在**仓库里。
- [ ] 确认 `node_modules`、`dist` 不在仓库里。
- [ ] 确认 schema 文件（如 `function/recipe_extraction_schema.json`、`SCHEMA.md`）都在。
- [ ] 确认代码目录 `CulinaryMaster`、`cooking-process`、`20260707-cooking-v3` 都在。

如果发现有不该传的文件已经被提交，参考第 8 节补救。

---

## 7. ⚠️ 上传后需要注意的几个坑

1. **README 里的示例链接会失效**：`README.md` 中引用了 `data/output/dish_西红柿炒鸡蛋_graph.json` 等示例文件，这些随 data 一起被忽略了。GitHub 上这些相对链接点击会 404。解决办法：要么在 README 中标注"示例文件不随仓库分发"，要么单独把示例放进一个不被忽略的目录（如 `examples/`）并更新链接。

2. **README 里有大量本机绝对路径**（`D:\work\cooking-code\...`）：别人 clone 后这些路径不适用。建议在 README 顶部补充"把路径替换为你本地的目录"的说明。

3. **本地密钥不要外泄**：`local-secrets.json` 只留在本地。如需团队协作，只提交 `local-secrets.example.json` 模板（其中 key 留空或写占位符）。

4. **仓库体积**：上传前可以用下面的命令预估被追踪文件的总体积，若仍过大，优先检查是否混入了图片、模型或视频文件：

   ```powershell
   git ls-files | ForEach-Object { (Get-Item $_).Length } | Measure-Object -Sum
   ```

---

## 8. 常见补救操作

**情况 A：还没 push，只是 add 错了文件**

```powershell
git reset                      # 撤销暂存区，保留本地文件
# 修改 .gitignore 后重新 git add -A
```

**情况 B：已经 commit 但还没 push**

```powershell
git rm --cached -r data                            # 从暂存/提交中移除，本地文件保留
git rm --cached CulinaryMaster/local-secrets.json
git commit -m "Remove data and secrets from tracking"
```

**情况 C：已经 push 了才发现问题**

需要从 git 历史中彻底清除（仅改 .gitignore 不够，历史里仍留有文件）：

```powershell
# 安装 git-filter-repo 后执行
git filter-repo --path data --path CulinaryMaster/local-secrets.json --invert-paths
git push origin main --force
```

> 如果泄露的是**密钥**，最稳妥的做法是**立即在 DeepSeek / Neo4j 后台轮换（重置）密钥**，因为只要 key 进入过公开仓库，就应视为已泄露。
>
> 注意：`--force` 会改写远程历史，团队协作时需提前通知其他人。

---

## 9. 命令速查表

| 目的 | 命令 |
| --- | --- |
| 查看状态 | `git status` |
| 放入暂存区 | `git add -A` |
| 提交 | `git commit -m "说明"` |
| 查看提交历史 | `git log --oneline` |
| 查看远程 | `git remote -v` |
| 推送 | `git push` |
| 拉取 | `git pull` |
| 检查某文件为何被忽略 | `git check-ignore -v 文件路径` |
| 列出已追踪文件 | `git ls-files` |
| 撤销暂存 | `git reset` |

---

## 10. 后续日常更新流程

```powershell
Set-Location "D:\work\cooking-code"
git add -A
git commit -m "本次改动说明"
git push
```

每次提交前建议先 `git status` 扫一眼，确认没有把 data 或密钥带进去。
