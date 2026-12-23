# Git 完整开发与服务器课程 / Git development and server course

适用于 Windows PowerShell 7、Linux Bash 和 macOS。先安装 Git（建议支持 `git switch`、`git init -b` 的现代版本）并运行 `git --version`。本教程用全新演示目录、示例主机和虚构文件，不要在生产项目照抄修改、删除或发布命令。服务器章节需要管理员授权，教学命令只供阅读，不会由 GitHelp 自动执行。

- `githelp course`：逐章只读讲义；`githelp course 1`：直接阅读第 1 章。
- `githelp lab`：20 关真实 Git 离线训练，自动验证目标；沙盒退出清理，进度按关卡 ID 保存。
- `githelp`：真实项目的状态与操作提示；不同于训练营。
- `ghhelp`：GitHub 平台的完整使用手册。Git 不依赖 GitHub。

## 01｜理解工作区、暂存区、仓库与服务器

开发者 A/B 各自在本机操作。工作区存普通项目文件；暂存区（index）记录下一次提交材料；本地 .git 保存提交图、对象及引用。服务器通常是 bare（裸仓库），没有普通项目工作区。远端仅是本机取名后的仓库地址。Git 的核心操作大多不需要联网。

```text
编辑文件 -> git add -> 暂存区 -> git commit -> 本地 .git
                                              |
                                           git push
                                              v
                                     服务器 bare / Git 托管
                                              ^
                              另一台开发机 fetch / pull
```

HEAD 指向当前分支或直接指向提交；分支是可移动引用，tag 通常是固定版本引用。commit 记录整个快照及父提交、作者、时间、说明；不是把整个文件夹复制一份。建议先完成 Lab 1–4。

## 02｜从零进行本地开发

在自己创建的空目录执行，不需要服务器：

```sh
git init -b main
git config --local user.name "Learner"
git config --local user.email "learner@example.invalid"
git status
```

通过编辑器建立 README.md，接着：

```sh
git add README.md
git diff --staged
git commit -m "docs: initialize project"
git log --oneline --decorate
git switch -c feat/demo
```

编辑、再次 git diff、add、commit。切回 main 前提交或储藏改动，`git switch main` 后 `git merge --ff-only feat/demo` 只接受快进。若分叉需先比较，不能盲目强推。验收：`git status` 干净，`git log --graph --oneline --all` 显示预期历史。取消暂存用 `git restore --staged -- README.md`，保留编辑。不想提交的改动先 stash 或复制备份。Lab 1–7。

## 03｜本机建立裸仓库服务器

PowerShell（演示创建在当前空的练习父目录，不需要管理员）：

```powershell
New-Item -ItemType Directory dev-a
git init --bare -b main .\server.git
Set-Location dev-a
git init -b main
git config --local user.name "Learner"
git config --local user.email "learner@example.invalid"
Set-Content README.md "demo"
git add README.md
git commit -m "init demo"
git remote add origin ../server.git
git push -u origin main
Set-Location ..
git clone ./server.git dev-b
Set-Location dev-b
git log --oneline
```

Bash/macOS：

```sh
mkdir dev-a
git init --bare -b main ./server.git
cd dev-a
git init -b main
git config --local user.name Learner
git config --local user.email learner@example.invalid
printf 'demo\n' > README.md
git add README.md
git commit -m "init demo"
git remote add origin ../server.git
git push -u origin main
cd ..
git clone ./server.git dev-b
cd dev-b
git log --oneline
```

dev-b 设自己的本地作者身份，编辑后提交并 push；dev-a 执行 fetch、status、pull --ff-only。比较双方 HEAD 与 `git ls-remote origin refs/heads/main`；验证两边同步。server.git 中的 refs/objects 是数据，不能在那里用 IDE 当工作区编辑。Lab 17（裸仓库）；Lab 18（File URL）。

## 04｜五种地址与四类 Git 传输机制

| 方式 | 示例 | 适合 | 认证与安全 |
|--|--|--|--|
| 本地路径 | D:/repos/demo.git / /srv/git/demo.git | 本机或挂载目录 | 文件权限 |
| file URL | file:///D:/repos/demo.git | 本机 Git 传输 | 文件权限 |
| SSH | ssh://git@192.0.2.10:22/srv/git/demo.git | 内网、远程开发 | SSH 密钥、主机校验、加密 |
| HTTPS | https://git.example.invalid/team/demo.git | 托管、企业代理 | TLS、Token/凭证助手 |
| Git | git://192.0.2.10:9418/demo.git | 公开只读分发 | 默认无认证、无加密 |

文件路径和 file:// 属于同一类本地文件传输，但实现可不同。直接本地 clone 可能用硬链接；`git clone --no-hardlinks <本地仓库> <新目录>` 更适合独立副本，仍须独立介质备份。SMB/NFS 属于文件系统共享而非额外 Git 网络协议：需 ACL、锁、独立备份，团队通常推荐 SSH/HTTPS。HTTP 明文、FTP/FTPS（历史兼容、低效）不推荐。原生 git:// 不应暴露私有数据、更不要开放匿名写入。

验证地址：`git remote -v`、`git ls-remote origin`（会联系已配置远端）。更换地址前保存旧 URL、核对仓库与权限：`git remote set-url origin <已确认的新URL>`。IPv6、非默认端口与空格路径按 URL 规则配置；SSH 的 git@host:path 是 SCP 风格，不等于本机路径。

## 05｜局域网 Linux SSH 裸仓库服务

以下是 Debian/Ubuntu 管理员示例，其他系统需对应包管理器。仅在测试服务器授权之后执行；使用非 root 的专用 git 用户、受控来源 IP、备份及最小权限。

服务器管理员：
```sh
sudo apt-get update
sudo apt-get install git openssh-server
sudo systemctl enable --now ssh
sudo adduser --disabled-password git
sudo install -d -o git -g git -m 0750 /srv/git
sudo -u git git init --bare -b main /srv/git/demo.git
sudo -u git install -d -m 0700 /home/git/.ssh
```

开发机：
```sh
ssh-keygen -t ed25519 -f ~/.ssh/githelp_lab_ed25519 -C "developer@example.invalid"
```
仅把 .pub 公钥经管理员审核加入专用用户的 authorized_keys（目录 0700、文件 0600、所有者 git）；不要发送私钥。首次创建且确认文件不存在时，管理员可用 `sudo install -o git -g git -m 0600 /path/to/approved.pub /home/git/.ssh/authorized_keys`；已有文件按行追加经批准的公钥，不覆盖其他用户。专用账号完成验证后按维护要求配置 Git shell，例如 `sudo usermod -s "$(command -v git-shell)" git`（先保证维护及备份路径）。客户端在 ~/.ssh/config 添加仅对本实验的 Host githelp-lab、HostName 实际服务器地址、User git、IdentityFile ~/.ssh/githelp_lab_ed25519，避免修改全局身份。管理员核对 sshd 配置、公钥认证与主机指纹，配置专用受限账号（git-shell 或 Git 托管服务）、来源地址和仓库 ACL；不关闭主机密钥校验，不共享 root。用受控 LAN 地址替换下面文档地址：

```sh
ssh -T githelp-lab
git ls-remote ssh://githelp-lab/srv/git/demo.git
git clone ssh://githelp-lab/srv/git/demo.git demo
```

空仓库的 ls-remote 可成功但无 refs。客户端在 clone 后设置身份、创建文件、提交，首次 push -u origin main；另一客户端 clone 并比对 HEAD。git-shell/托管账号的 SSH 测试可能正常拒绝交互 shell，不能只按退出码判定 Git 访问失败。权限问题核对仓库所有者、父目录执行权限和密钥；网络问题检查服务状态、端口、防火墙是否授权。不要为绕过 403 全局放宽权限。

## 06｜Windows 服务器（OpenSSH 或自建托管）

Windows 10/11 或支持版本的 Windows Server，安装 Git for Windows 与 OpenSSH Server。先在管理员 PowerShell 查询：

```powershell
Get-WindowsCapability -Online | Where-Object Name -like 'OpenSSH.Server*'
Get-Service sshd -ErrorAction SilentlyContinue
```

确有授权且组件未安装时：`Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0`，安装可能自动创建默认入站防火墙规则；管理员先检查并将规则限制为授权实验网段，再 `Start-Service sshd`、`Set-Service -Name sshd -StartupType Automatic`（长期服务才需要自动启动）。不要默认开公网。建立普通专用 Git 用户，使用 NTFS ACL 仅授予仓库目录及公钥所需权限；普通用户的公钥文件为其 .ssh/authorized_keys，管理员组另有专用规则（不建议使用管理员账户作为 Git 用户）。

为专用用户登录的服务器终端配置可找到 Git 的 PATH，建立独立目录：
```powershell
git --version
New-Item -ItemType Directory C:\GitRepos
git init --bare -b main C:\GitRepos\demo.git
```

客户端先 `ssh gituser@<测试服务器>` 确认账户、指纹与 Git PATH；用 `git ls-remote "ssh://gituser@<测试服务器>/C:/GitRepos/demo.git"` 试验（路径解析取决于服务器 shell/Git 配置，应以实际 SSH 访问结果为准）。若受限账号不能启动 Git 命令，优先采用 Gitea 等托管并使用界面提供的仓库 URL。两台客户端按第 05 章测试 clone/push/fetch。关闭实验时停止测试服务、回收仅为实验新增的防火墙规则/账号，保留仓库备份。GitHelp 不安装服务、不修改防火墙。

参考 Microsoft 官方 OpenSSH 入门：https://learn.microsoft.com/windows-server/administration/openssh/openssh_install_firstuse ；Git for Windows/OpenSSH 版本和路径以所在机器为准。

## 07｜HTTPS、自建 Gitea 与托管平台

推荐小团队使用已有 Git 服务（Gitea/GitLab/GitHub 或组织已有托管），因为权限、PR、审计、Web 页面和备份比裸仓库更易统一。Git smart HTTP 需要 Git-aware HTTP 服务，普通静态文件服务器不能提供完整 push。以下采用 Gitea 官方安装说明，选择适合主机的固定版本及部署方式：
https://docs.gitea.com/installation/

部署流程：独立服务账号和数据目录；按官方教程安装二进制或容器；绑定内网监听并经授权配置 HTTPS 反向代理及可信证书；初始化数据库（小型演练可 SQLite，生产按并发与备份策略选数据库）；创建管理员和普通用户；关闭不需要的匿名注册；新建**私有** demo 仓库，授予开发者只需要的读写权限；配置备份并实际恢复。不要在公网用明文 HTTP 登录，不要将 PAT 放入 URL 或日志。

**可复现的本机容器演练**（Linux/Windows Docker Desktop 均须已授权安装 Docker Compose；只监听本地，不部署到生产）：

新建独立目录及 compose.yaml。先从官方发行页面选取已审核的固定 Gitea 镜像版本，在同目录 .env 填写 GITEA_IMAGE=docker.gitea.com/gitea:<已审核版本>（实际替换尖括号；不要提交该文件中的秘密）。使用持久化命名卷：

```yaml
services:
  gitea:
    image: ${GITEA_IMAGE:?set reviewed version}
    environment:
      GITEA__server__ROOT_URL: http://127.0.0.1:3000/
    ports:
      - "127.0.0.1:3000:3000"
    volumes:
      - gitea-data:/data
volumes:
  gitea-data:
```

运行 `docker compose config` 检查，`docker compose up -d` 启动，`docker compose ps` / `docker compose logs` 检查；打开 http://127.0.0.1:3000 初始化，数据库选择 SQLite3，设置专用管理员，禁用自由注册。新建私有 demo 仓库和普通开发账号，令牌仅输入凭据助手。这个 HTTP 仅限本机隔离演示，不在 LAN/公网传密码。用界面的 HTTP 地址完成一次 clone/push/fetch 验证。停止用 docker compose down（不要加 -v；保留数据卷）；再 up -d 并确认仓库仍存在。

真正的 HTTPS 内网部署需先由管理员配置可信域名与证书，将 GITEA__server__ROOT_URL 改为 https://真实域名/，反向代理转发至仅绑定本机的 3000；通过代理的 TLS 验证且限 ACL，保留转发的 Host 与协议。示例 Nginx server（证书由管理员签发，替换示例域名及路径后先 nginx -t 再按变更流程 reload）：

```nginx
server {
    listen 443 ssl;
    server_name git.example.invalid;
    ssl_certificate /path/to/trusted/fullchain.pem;
    ssl_certificate_key /path/to/trusted/private.key;
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

正式写入失败时还要核对代理上传大小限制、超时、服务日志以及 Git LFS 配置；不要用跳过 TLS 验证解决。安装/反代说明：https://docs.gitea.com/installation/install-with-docker/ 和 https://docs.gitea.com/administration/reverse-proxies 。

客户端（使用页面给出的真实 HTTPS/SSH 地址，不用文档占位地址）：
```sh
git clone https://git.example.invalid/team/demo.git
cd demo
git remote -v
git fetch origin
git switch -c feat/demo
```
编辑文件、add、commit、push -u origin HEAD。在网站创建 PR，审查、CI 通过后合并；另一客户端 fetch 并快进 main。认证用托管支持的令牌/凭据管理器或 SSH key。验证无权用户 push 被拒、授权用户能够推送、证书正常、备份恢复可读取已发布提交。GitHub 的 gh CLI 是专用工具，不适用于所有自建服务器；平台 CLI/token 各自管理。HTTP 401 先查认证、403 查权限、SSL 错误查可信证书链，不能建议 `http.sslVerify=false`。

## 08｜原生 Git 协议和临时回环测试

只在自建的隔离演示目录启动，示例端口若被占用请换一个。不需要公网，也不启用 receive-pack。

Linux/Bash：
```sh
mkdir -p git-lab
git init --bare -b main git-lab/demo.git
touch git-lab/demo.git/git-daemon-export-ok
git daemon --verbose --reuseaddr --listen=127.0.0.1 --port=19418 --base-path="$(pwd)/git-lab" --strict-paths "$(pwd)/git-lab/demo.git"
```
PowerShell（Git 安装需有 git daemon 子命令）：
```powershell
New-Item -ItemType Directory git-lab
git init --bare -b main git-lab/demo.git
New-Item -ItemType File git-lab/demo.git/git-daemon-export-ok
$root = (Resolve-Path git-lab).Path
git daemon --verbose --reuseaddr --listen=127.0.0.1 --port=19418 "--base-path=$root" --strict-paths "$root/demo.git"
```
先按第 03 章从文件路径向这个裸仓库推送一条演示提交，启动 daemon；另开终端运行 `git clone git://127.0.0.1:19418/demo.git git-client`，确认 git log；默认 `git push` 不获授权，切勿打开匿名写入。Ctrl+C 停止测试服务。该协议不加密，不用于私有或生产仓库。HTTP/SSH 要单独配置鉴权，不是改一下 URL 就能自动跨协议访问。

## 09｜多远端、分支管理及同步

举例：origin 是自己控制的仓库，upstream 是上游项目。用户必须先核对两个地址及权限。
```sh
git remote -v
git remote add upstream https://git.example.invalid/upstream/demo.git
git fetch upstream
git switch main
git log --oneline --left-right HEAD...upstream/main
git merge --ff-only upstream/main
git push origin main
```
若分叉，停止快进、评估 merge 或自己未发布分支的 rebase；不要擅自向 upstream push。需要不同拉取与推送地址时可配置 `git remote set-url --push origin <授权地址>`，但两端必须确实表示同一个逻辑仓库；不同托管或不同仓库优先独立 remote 名称。检查 `git remote get-url --push origin` 和 `git branch -vv`。Lab 19。发布到服务器只是源码同步，不代表构建、部署成功。

## 10｜进阶：合并、变基、移植、撤回、恢复

普通 merge 保留双方历史，冲突时 `git status` → 编辑冲突文件（核对双方）→ git add → git merge --continue。放弃用 git merge --abort，开始前工作区应干净。Rebase 仅用于自己未共享的提交，git fetch → git rebase origin/main；冲突时 HEAD 是新基线而非原作者的版本，检查实际内容，git add → git rebase --continue；不确定用 --abort。不要强推共享 main。

用 `git cherry-pick <已核对的提交ID>` 移植指定修复；检查先决依赖及测试，不要整条历史覆盖。已推送的错误用 `git revert <提交ID>` 创建反向提交再推送，合并提交需确认主线父提交；不要 reset 共享历史。仅未推送的最近提交可以 `git reset --soft HEAD~1` 保留文件和暂存。误删引用后 `git reflog` 检查本机日志并 `git branch recovered <正确ID>` 保全新分支，避免继续清理与 GC；未提交文件不能靠 reflog 保证恢复。Lab 8–11。

## 11｜回归定位：哪个提交引入错误

```sh
git log --oneline -- path/to/file
git blame path/to/file
git log -S "曾经存在的字符串" -- path/to/file
git bisect start
git bisect bad <确认失败的版本>
git bisect good <确认正常的版本>
```
每次编译、运行同一测试，结果明确才输入 git bisect good/bad；不能测试用 git bisect skip。直到 Git 报 first bad commit，记录 ID、查看 `git show <ID>`，最后 git bisect reset 回到原分支。不要从提交作者推断原因；必要时复现实机配置、SDK 版本和数据。Lab 12。

## 12｜发布、Tag、Worktree 与子模块

发布需测试、核对分支和构建物、确认有权限后 `git tag -a v1.0.0 -m "Release v1.0.0"`、`git push origin v1.0.0`；托管平台 Release 是额外元数据和附件。备份发布包、记录哈希，错误发布以新版本修复，不覆盖别人已用的 tag。回查旧版本用新分支/独立工作树，别 reset 正常生产分支。

```sh
git worktree add -b release/test ../release-worktree
git worktree list
```
为各工作树设置独立构建输出。依赖可用子模块固定提交：
```sh
git submodule add https://git.example.invalid/team/dependency.git deps/vision
git add .gitmodules deps/vision
git commit -m "Pin dependency"
git submodule status
```
克隆副本执行 git submodule update --init --recursive；更新依赖应在依赖仓库先测试并正常推送，宿主再提交 gitlink。旧版宿主保留旧依赖引用。不要将第三方许可证、私密路径或 API key 混进源码；预览项目必须遵守依赖的使用授权。Lab 13–15。

## 13｜忽略规则、LFS、密钥与大型产物

示例 .gitignore：`build/`、`*.log`、`*.user`、本机私有配置。先 git check-ignore 与 git status，git add 后再 diff --staged；已跟踪文件需显式处理（git rm --cached 保留工作区文件但会改变共享索引，先与团队确认）。密钥进入历史时立即撤销/轮换，清理历史需要规划、授权，不能只添加 .gitignore。

LFS 不是普通 Git 内建服务：确认 Git LFS 安装、服务器支持和存储额度后，在专用试验仓库：
```sh
git lfs version
git lfs install --local
git lfs track "*.psd"
git add .gitattributes
git add sample.psd
git lfs ls-files
git commit -m "Track large assets"
git push
```
另一客户端 clone、git lfs pull，验证原始大小及 SHA-256。LFS 指针和实际对象分开存储；旧历史大文件不会自动迁移，lfs migrate import 会改写历史，不在共享库盲跑。不要把保密素材提交公共仓库。Lab 16 演练 ignore；LFS 需独立安装及真实服务验收，非默认沙盒。

## 14｜离线迁移、备份与恢复

在已确认允许复制的源仓库执行 `git bundle create backup.bundle --all`；`git bundle verify backup.bundle`；传输时核对 SHA-256、访问权限和介质安全。另建新目录 `git clone backup.bundle restored`，比较 git log、HEAD、tag、必要 refs。bundle 不包含未提交的工作区、新文件、外置 SDK、LFS 实体、托管 issue/PR/权限数据库等。托管服务器须使用平台支持的完整备份、覆盖数据库、配置、附件、LFS 及仓库数据，做实际恢复演练。不要拿正在写入的 .git 目录直接做普通复制当唯一备份。Lab 20。

## 15｜训练营安全边界、验收和诊断

前 7 关基础，8–12 进阶，13–16 项目管理，17–20 仓库与服务器。每关真实创建本机临时工作仓库与裸仓库；练习仅允许课程命令及常见本地安全检查，禁止 gh、任意外部地址和全局配置，尽量隔离 Git 环境变量和配置。不是 OS 安全隔离容器，不要输入凭据或真实仓库路径。退出仅清理临时练习目录；真实命令用另一模式，服务器操作须自己授权。课程 05–08、LFS 属部署/协议教学与验收清单，默认不启动 SSH/HTTP/daemon、不接触真实服务器。每一步错了先看 status、日志和当前操作状态；githelp diagnose 用脱敏错误行。

- 教程验收：在两个独立客户端测试 clone、commit、push、fetch、分叉拒绝、授权拒绝、断网恢复及备份恢复；私有数据不走匿名 Git。
- Windows 注意引号、路径、SSH 客户端、凭据助手、CRLF；用仓库 .gitattributes 统一换行策略，不随意全局改 core.autocrlf。
- 参考 Git 官方教程：https://git-scm.com/book/zh-tw/v2 ；Git 传输协议：https://git-scm.com/book/en/v2/Git-on-the-Server-The-Protocols ；命令文档：https://git-scm.com/docs ；Gitea：https://docs.gitea.com/ ；LFS：https://git-lfs.com/ 。
