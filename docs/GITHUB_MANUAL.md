# GitHub 使用手册（详细版）

> 本手册对照 GitHub 官网（github.com / docs.github.com）的实际工作流编写，覆盖从注册账号到处理 PR 冲突的完整流程。
> 所有命令都可在终端直接执行；`gh` 开头的命令需要 GitHub CLI（`winget install GitHub.cli`，可选）。
> 快速打开本手册：终端输入 `ghhelp`（Glow 渲染）或 `ghhelp nvim`（Neovim 编辑）。

---

## 目录

1. [核心概念（对照官网）](#一核心概念)
2. [账号与安全](#二账号与安全)
3. [创建仓库](#三创建仓库)
4. [日常提交工作流](#四日常提交工作流)
5. [分支管理](#五分支管理)
6. [远端与同步](#六远端与同步)
7. [Pull Request 完整流程](#七pull-request-完整流程)
8. [Issues 与 Discussions](#八issues-与-discussions)
9. [撤销与急救](#九撤销与急救)
10. [标签与 Release](#十标签与-release)
11. [GitHub Actions 入门](#十一github-actions-入门)
12. [gh CLI 速查](#十二gh-cli-速查)
13. [常见错误急救](#十三常见错误急救)
14. [命令总表](#十四命令总表)

---

## 一、核心概念

GitHub 官网首页的点选操作，最终都对应到这几个 git 概念。理解了对应关系，网页和命令行可以互相替代。

| GitHub 网页上的概念 | 对应 git 命令 | 说明 |
|---|---|---|
| **Repository（仓库）** | `git init` / `git clone` | 一个项目 = 一个仓库，含全部历史 |
| **Commit（提交）** | `git commit` | 一次快照记录，不可轻易更改 |
| **Branch（分支）** | `git switch -c` | 指向某条提交历史的可移动指针，默认 `main` |
| **Compare / pull request** | `git push` + 网页 | 「请求别人把我的分支合并过去」 |
| **Fork** | `git clone` 别人的仓库 | 复制别人的仓库到自己账号下 |
| **Merge（合并）** | `git merge` | 把一个分支的改动并入另一个分支 |
| **Rebase** | `git rebase` | 把提交搬到另一条基线上，历史更直 |
| **Clone（克隆）** | `git clone <url>` | 下载整个仓库（含历史）到本地 |
| **Star / Watch** | 纯网页功能 | 收藏 / 关注通知，git 无对应 |

> 官网页面右上角 **「<> Code」绿色按钮 → Code 标签 → Clone** 里的 HTTPS/SSH 地址，就是 `git clone` 用的地址。

---

## 二、账号与安全

### 2.1 注册与用户名

1. 打开 <https://github.com/signup>，填邮箱、密码、用户名。
2. 用户名就是你的主页地址：`github.com/用户名`，仓库地址也是 `github.com/用户名/仓库名`。起名用小写字母加连字符（例如 `2774326573`）。

### 2.2 SSH 密钥（推荐，配好之后 push/pull 永远免密）

```sh
# 1. 生成密钥（邮箱换成你的 GitHub 邮箱；一路回车即可）
ssh-keygen -t ed25519 -C "you@example.com"

# 2. 查看公钥内容并复制
cat ~/.ssh/id_ed25519.pub
```

3. 打开 <https://github.com/settings/keys> → **New SSH key** → 粘贴公钥内容 → Add。
4. 测试（第一次连接输 `yes`）：

```sh
ssh -T git@github.com
# 成功会显示: Hi 用户名! You've successfully authenticated...
```

对照官网：**Settings → SSH and GPG keys** 页面。

### 2.3 HTTPS + Token（不想用 SSH 时的替代）

GitHub 已不允许账号密码推代码。用 HTTPS 远端时，push 会要求登录：

- **Git Credential Manager**（Windows Git 自带）：第一次 push 弹浏览器授权，之后自动记住，无需手动建 token。
- **Personal Access Token（PAT）**：官网 **Settings → Developer settings → Personal access tokens → Tokens (classic)** → Generate new token，勾选 `repo` 权限；生成的 token 当作密码用，用户名填 GitHub 用户名。
- 本项目安装的 Git 已带 Credential Manager，一般无需手动处理。

### 2.4 双重验证（2FA）

官网 **Settings → Password and authentication → Two-factor authentication**。可用 TOTP 应用（如 Microsoft Authenticator）或 passkey。2023 年后提交代码强制要求开启。

---

## 三、创建仓库

### 方式 A：网页创建 → 本地克隆（新手推荐）

1. 官网右上角 **＋ → New repository**（或打开 <https://github.com/new>）。
2. 填仓库名（如 `my-project`）；Public（公开）/ Private（私有）二选一；勾 **Add a README** 初始化。
3. 点 **Create repository**，复制地址，然后：

```sh
git clone git@github.com:用户名/my-project.git
cd my-project
```

### 方式 B：本地已有代码 → 推上去

```sh
cd 已有的项目目录
git init
git add -A
git commit -m "首次提交"
git branch -M main                # 本地默认分支改名为 main
git remote add origin git@github.com:用户名/my-project.git
git push -u origin main           # -u 记住远端，以后 git push 即可
```

网页上建一个**空仓库**（不勾 README）再执行上面命令，是最不容易出错的路径。

### 方式 C：gh CLI 一条命令

```sh
gh repo create my-project --public --clone --source=.
gh repo create my-project --private            # 只在远端创建
```

### 删除 / 改名（对照官网）

- 改名：仓库页 **Settings → General → Repository name**。改完本地执行 `git remote set-url origin 新地址`。
- 删除：**Settings → General → 拉到最底 Danger Zone → Delete this repository**（要求输入仓库名确认，不可恢复）。

---

## 四、日常提交工作流

每天写代码就是这一套循环，熟练后一分钟内完成：

```sh
git status                 # ① 看改了什么（红=未暂存，绿=已暂存）
git diff                   # ② 逐行确认改动内容
git add <文件>              # ③ 暂存单个文件（或 git add -A 全部）
git commit -m "修复登录页报错"  # ④ 提交，说明写「做了什么」
git push                   # ⑤ 推送到 GitHub
```

### commit message 写法

- 一行内写完，**动词开头**：「添加登录接口」「修复: 文件列表分页错误」。
- 想关联 issue：消息里写 `#12`；写 `fix #12` 合并后自动关闭该 issue（对照官网 docs: *Closing issues using keywords*）。

### .gitignore：哪些文件不该传

仓库根目录建 `.gitignore`，每行一个规则：

```gitignore
build/            # 忽略整个目录
*.log             # 忽略所有 .log
config.local.json # 忽略含密钥的本地配置
!config.example.json  # 感叹号 = 例外，这个要保留
```

官方模板集合：<https://github.com/github/gitignore>（C++、Python、VisualStudio 等现成文件）。

已经提交过的文件加进 .gitignore 不会自动删除跟踪，要执行：

```sh
git rm --cached 文件名        # 停止跟踪但保留本地文件
git commit -m "停止跟踪 日志文件"
```

---

## 五、分支管理

### 为什么用分支

`main` 保持随时可发布的状态；每个新功能/修复开一条分支，做完合并回去。对照官网 PR 页面的 **Branch: xxx → main** 就是这样一条分支。

### 常用操作

```sh
git branch                    # 列出本地分支（* 是当前）
git switch -c feature/login   # 新建并切换到新分支
git switch main               # 切回 main
git merge feature/login       # 把功能分支合回 main（先切到 main）
git branch -d feature/login   # 合并完删除分支
```

### 命名约定（团队协作时保持一致）

```
feature/xxx    新功能
fix/xxx        修复
hotfix/xxx     线上紧急修复
docs/xxx       文档
```

### 查看与对比

```sh
git log --oneline --graph --all   # 图形化看全部分支历史
git diff main feature/login       # 两个分支的差异
```

---

## 六、远端与同步

### 远端（remote）概念

`origin` 是远端仓库的默认别名。一个仓库可以有多个远端（例如 fork 后：`origin` 指自己的副本，`upstream` 指原仓库）。

```sh
git remote -v                       # 查看已配置的远端
git remote add upstream 原仓库地址    # 添加上游远端
git remote set-url origin 新地址     # 改地址（仓库改名后用）
git remote remove upstream          # 删除远端
```

### fetch / pull / push 的区别

| 命令 | 动作 | 何时用 |
|---|---|---|
| `git fetch` | 只下载远端更新，不动本地代码 | 想先看看别人改了什么 |
| `git pull` | fetch + 合并到当前分支 | 接受别人的更新 |
| `git push` | 上传本地提交 | 你有新提交要发布 |

**推送前先拉取**是好习惯：如果远端有你没有的提交，直接 push 会被拒绝（见[常见错误](#十三常见错误急救)）。

### 保持 fork 与原仓库同步（对照官网 fork 页面的 Sync fork 按钮）

```sh
git fetch upstream
git switch main
git merge upstream/main
git push
```

---

## 七、Pull Request 完整流程

PR（拉取请求）= 「请求仓库维护者把我的分支合并过去」。给开源项目贡献代码的标准流程：

### 1. Fork

网页打开目标仓库 → 右上角 **Fork** → Create fork。你的账号下会出现 `你的用户名/仓库名`。

### 2. 克隆你的 fork，并连接上游

```sh
git clone git@github.com:你的用户名/目标仓库.git
cd 目标仓库
git remote add upstream git@github.com:原作者/目标仓库.git
```

### 3. 开分支改代码

```sh
git switch -c fix/typo-in-readme
# ... 修改文件 ...
git add -A && git commit -m "修正 README 拼写"
```

### 4. 推送并创建 PR

```sh
git push -u origin fix/typo-in-readme
```

推完终端会给出一条 **Create a pull request** 链接（GitHub 服务端生成）；网页打开后填标题说明 → **Create pull request**。gh CLI 也可以：

```sh
gh pr create --title "修正 README 拼写" --body "修复 #123 提到的拼写错误"
```

### 5. 审查与修改（对照官网 PR 页签）

- **Conversation**：讨论区，reviewer 留言在这里。
- **Files changed**：逐行差异；点行号旁 ＋ 可以留行内评论。
- reviewer 要求修改 → 本地同一分支继续改 → commit → push。**push 后 PR 自动更新**，不需要重开 PR。

### 6. 合并与清理

PR 页面绿色 **Merge pull request** 按钮三种方式：

| 方式 | 效果 | 适用 |
|---|---|---|
| Create a merge commit | 保留分支全部提交 + 一个合并提交 | 默认，历史完整 |
| Squash and merge | 分支多个提交压成一个 | 小功能，历史干净 |
| Rebase and merge | 直线性拼接，无合并提交 | 追求线性历史 |

合并后：

```sh
git switch main
git pull
git branch -d fix/typo-in-readme
git push origin --delete fix/typo-in-readme   # 删远端分支（网页按钮也可删）
```

---

## 八、Issues 与 Discussions

### Issues：跟踪任务和缺陷（对照官网 Issues 页签）

- 网页 **New issue** 新建；Label（标签）分类（bug / enhancement / documentation）；Assignees 指派负责人。
- 提交信息写 `fix #12`，PR 合并进默认分支后自动关闭 #12。
- `gh issue list` / `gh issue create --title "..." --body "..."` 命令行同样可以。

### Discussions：问答与讨论区

仓库页 **Discussions** 页签，适合「怎么用」「未来计划」这类不对应代码改动的话题。默认未开启：**Settings → General → Features 勾选 Discussions**。

---

## 九、撤销与急救

按场景选择，**先想清楚要撤销什么**：

| 场景 | 命令 | 危险度 |
|---|---|---|
| 改乱了，还没 add | `git restore <file>` | 丢弃后不可恢复 |
| add 错了文件 | `git restore --staged <file>` | 无风险，只是取消暂存 |
| commit 信息写错，还没 push | `git commit --amend`（改说明直接改；漏文件先 add 再 --amend） | 未推送时安全 |
| commit 整个不要了，还没 push | `git reset --soft HEAD~1`（改动退回暂存区） | 无风险 |
| 已经 push 的提交要撤销 | `git revert <提交号>` | 安全，生成反向提交 |
| 一时手快 reset 错了 | `git reflog` 找回提交号 → `git reset --hard <提交号>` | reflog 是救命稻草 |
| force push 要不要用 | `git push --force-with-lease` | ⚠️ 会覆盖远端历史，别人拉取会冲突；确认只有自己在用这条分支才用 |

> 官网对应文档：docs.github.com → *About Git rebase* / *Undoing commits*。原则：**公共分支上永远用 revert，不用 reset + force push**。

---

## 十、标签与 Release

### 标签（tag）：给某个提交贴上版本号

```sh
git tag                        # 列出
git tag v1.0.0                 # 在当前提交打标签
git tag v0.9.0 <提交号>         # 在指定提交打标签
git push origin v1.0.0         # 推送单个标签（push 默认不推标签）
git push --tags                # 推送全部标签
git tag -d v1.0.0              # 删除本地标签
git push origin --delete v1.0.0  # 删除远端标签
```

### Release：正式发布（对照官网 Releases 页）

1. 网页仓库右侧 **Releases → Create a new release**。
2. 选一个 tag（或现场新建）→ 填标题和更新日志 → 可附编译好的 zip/exe → **Publish release**。
3. gh CLI：`gh release create v1.0.0 --title "v1.0.0" --notes "首个正式版" ./产物.zip`

---

## 十一、GitHub Actions 入门

仓库根目录建 `.github/workflows/ci.yml`，每次 push 自动执行：

```yaml
name: CI
on: [push, pull_request]
jobs:
  build:
    runs-on: ubuntu-latest       # GitHub 免费提供的虚拟机
    steps:
      - uses: actions/checkout@v4        # 拉取代码
      - run: echo "在这里写构建命令"
```

推上去后仓库 **Actions** 页签看运行结果（绿色 ✓ / 红色 ✗）。本项目 `newWindowsEvn` 的 `.github/workflows/validate.yml` 就是一个真实例子。

公开仓库 Actions 免费使用；私有仓库按分钟计费（每月有免费额度）。

---

## 十二、gh CLI 速查

安装：`winget install GitHub.cli`，然后 `gh auth login` 一次登录。网页能做的大事 gh 都能做：

```sh
gh repo clone 用户名/仓库         # 克隆（= git clone）
gh repo create 名字 --public      # 创建仓库
gh pr list / pr status / pr checkout 12   # PR 列表 / 我的 PR / 拉下 PR 代码
gh pr create --fill              # 用 commit 信息自动填 PR
gh pr merge 12 --squash          # squash 合并 PR #12
gh issue list / issue create     # Issues
gh release create v1.0 产物.zip  # 发布
gh browse                        # 在浏览器打开当前仓库（快速抵达官网）
```

---

## 十三、常见错误急救

### push 被拒（rejected / non-fast-forward）

```
! [rejected] main -> main (fetch first)
```

原因：远端有别人（或你在别处）的提交，本地没有。先拉取再推：

```sh
git pull --rebase      # 把本地提交搬到远端提交之后，历史直
git push
```

### 合并冲突（merge conflict）

```
CONFLICT (content): Merge conflict in main.c
```

打开冲突文件，找 `<<<<<<<` / `=======` / `>>>>>>>` 标记，手动保留正确内容后：

```sh
git add main.c
git commit              # 或 git rebase --continue（rebase 中发生的冲突）
```

放弃这次合并：`git merge --abort` / `git rebase --abort`。

### 不小心进入 detached HEAD

```
You are in 'detached HEAD' state.
```

你切到了某个历史提交。只是看看：`git switch main` 回来即可。
如果已经在这里改了东西：`git switch -c 新分支名` 把改动保存成分支。

### 不小心把大文件 / 密钥提交了

- 还没 push：`git reset --soft HEAD~1` → 修好 .gitignore → 重新提交。
- 已 push：大文件用 **Git LFS**（`git lfs install; git lfs track "*.psd"` 后正常提交）；密钥立即在服务商处吊销并更换，然后考虑清理历史（`git filter-repo`，有风险，可开新仓库重推）。

### 提示 line endings 警告（LF/CRLF）

Windows 正常现象。用 `.gitattributes` 统一（本项目就是这么做的）：`*.sh text eol=lf`、`*.bat text eol=crlf`，一劳永逸。

---

## 十四、命令总表

| 场景 | 命令 |
|---|---|
| 获取仓库 | `git clone <url>` / `gh repo clone 用户名/仓库` |
| 看状态 | `git status` / `git log --oneline` / `git diff` |
| 提交推送 | `git add -A` → `git commit -m "..."` → `git push` |
| 同步更新 | `git pull` / `git fetch` |
| 分支 | `git switch -c 新分支` / `git merge 分支` / `git branch -d 分支` |
| 撤销 | `git restore` / `git revert <提交>` / `git reset --soft HEAD~1` |
| 救命 | `git reflog` / `git stash pop` |
| 发布 | `git tag v1.0` → `git push origin v1.0` → 网页 Release |
| 快速抵达官网 | `gh browse`（仓库页）/ `gh pr list --web` |

> 官方文档入口：<https://docs.github.com>（中文切换：页面右下角语言菜单）。
> git 本体手册：`git help <命令>`（如 `git help rebase`）。

---

*本手册属于 newWindowsEvn 项目文档。发现过时内容欢迎提 issue 或 PR。*
