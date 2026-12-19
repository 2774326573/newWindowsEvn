# Help functions follow the system UI language: Chinese for zh*, English otherwise.
function devhelp {
    if ((Get-UICulture).Name -match '^zh') {
        $lines = @(
            'PowerShell 7 + Neovim 工作流'
            '  Esc/i/h/j/k/l/w/b   Vi 风格命令编辑（PSReadLine）'
            '  Ctrl+R / Ctrl+T     搜历史 / 选路径（PSFzf）'
            '  v [file]            打开 Neovim'
            '  ff                  fzf 选文件并用 Neovim 打开'
            '  ftext [text]        搜文件内容并跳到匹配行'
            '  Esc :               空行输入 vf 搜文件 / grep / help'
            '  y                   Yazi 文件管理（退出时同步目录）'
            '  z <keyword>         跳到去过的目录'
            '  ll / catp           目录列表 / 语法高亮预览'
            '  gs / gd / gl        Git 状态 / 差异 / 简短日志'
            '  lg / croot          Lazygit / 跳到 Git 仓库根目录'
            '  build               自动检测 xmake 或已配置的 CMake'
            '  cmconfig / cmtest   配置 CMake / 跑 CTest'
            '  devhelp             显示这份快捷键速查'
            '  githelp             Git 交互练习 / githelp quick 速查'
            '  ghhelp [nvim|pdf]   GitHub 使用手册（Glow 渲染 / nvim / 打开导出版）'
        )
    } else {
        $lines = @(
            'PowerShell 7 + Neovim workflow'
            '  Esc/i/h/j/k/l/w/b   Vi-style command editing (PSReadLine)'
            '  Ctrl+R / Ctrl+T     Search history / select a path (PSFzf)'
            '  v [file]            Open Neovim'
            '  ff                  Pick a file with fzf and edit in Neovim'
            '  ftext [text]        Search file contents and jump to the matching line'
            '  Esc :               On an empty line, insert vf for files / grep / help'
            '  y                   Yazi with directory sync on exit'
            '  z <keyword>         Jump to a previously visited directory'
            '  ll / catp           Directory list / syntax-highlighted preview'
            '  gs / gd / gl        Git status / diff / short log'
            '  lg / croot          Lazygit / go to Git repository root'
            '  build               Auto-detect xmake or configured CMake'
            '  cmconfig / cmtest   Configure CMake / run CTest'
            '  devhelp             Show these shortcuts'
            '  githelp             Git practice / githelp quick'
            '  ghhelp [nvim|pdf]   GitHub manual (Glow render / nvim / open export)'
        )
    }
    $lines | ForEach-Object { Write-Host $_ }
}

function githelp {
    param([string]$Mode = 'home', [string]$CommandLine)
    if ($Mode -eq 'home') {
        $showMenu = $true
        while ($true) {
            if ($showMenu) { Write-Host "`n1  查看仓库状态    2  真实执行与自动诊断    3  模拟练习    4  命令速查    q  退出" }
            $showMenu = $true
            Write-Host '请输入编号、q 或 git / gh 指令（真实执行）：' -NoNewline
            $choice = [Console]::ReadLine()
            if ($null -eq $choice -or $choice -eq 'q') { return }
            switch ($choice.Trim()) {
                '1' { githelp status; $showMenu = $false }
                '2' { githelp run }
                '3' {
                    githelp menu
                    Write-Host '输入主题名（如 commit），q 返回：' -NoNewline
                    $topic = [Console]::ReadLine()
                    if ($topic -and $topic -notin 'q','run','home','diagnose') { githelp $topic }
                }
                '4' { githelp quick }
                default {
                    if ($choice.Trim() -cmatch '^(git|gh)(\s|$)') {
                        githelp run -CommandLine $choice.Trim()
                        $showMenu = $false
                    } else { Write-Host '请输入 1–4、q 或完整的 git / gh 指令' }
                }
            }
        }
    }
    if ($Mode -eq 'run') {
        $helper = Join-Path $PSScriptRoot '../githelp.py'
        if (!(Test-Path $helper)) { $helper = Join-Path $PSScriptRoot '../../../scripts/githelp.py' }
        if ($CommandLine) { & python -I -X utf8 $helper --once $CommandLine }
        else { & python -I -X utf8 $helper }
        return
    }
    $zh = (Get-UICulture).Name -match '^zh'
    if ($Mode -eq 'quick') { Show-GitQuickReference; return }
    if ($Mode -eq 'diagnose') {
        if ($zh) { Write-Host '粘贴一行报错，先去掉令牌、密码和私有地址。' }
        else { Write-Host 'Paste one error line without credentials or private URLs.' }
        $problem = [Console]::ReadLine()
        $Mode = switch -Regex ($problem) {
            'rebase.*conflict|could not apply' { 'rebase'; break }
            'conflict|unmerged|needs merge' { 'conflict'; break }
            'protected branch|gh006|gh013' { 'protected'; break }
            'non-fast-forward|fetch first' { 'errors'; break }
            'would be overwritten|unstaged changes' { 'blocked'; break }
            'authentication failed|permission denied|403|permission to|repository not found' { 'auth'; break }
            'checks failed|workflow failed|process completed with exit code' { 'actions'; break }
            default { 'status' }
        }
        if ($Mode -eq 'status') { Write-Host '未识别，先检查 git status 和报错原文，暂勿重置或强推。' }
        else {
            switch ($Mode) {
                'errors' { Write-Host '推送被拒。先运行 git status。若有改动，先提交或保存。工作区干净后运行 git fetch，再用 git status -sb 判断。仅落后可用 git pull --ff-only，已分叉先用 git log --oneline --left-right "HEAD...@{upstream}" 检查，勿强推。' }
                'conflict' { Write-Host '运行 git status 确认操作类型，git diff --name-only --diff-filter=U 列出冲突。逐个编辑并清除冲突标记，git add -- <文件> 后复查 git status。只有合并中且冲突全部解决才用 git merge --continue；变基用 git rebase --continue。' }
                'rebase' { Write-Host '先用 git status 检查。修复冲突后用 git add -- <文件> 暂存，再运行 git rebase --continue。若还有冲突，重复上述步骤。需要放弃变基时先备份手动修改，再用 git rebase --abort。' }
                'blocked' { Write-Host '用 git status 查看改动。需要保留时可先 git stash push -u，确认保存成功后再 git pull --ff-only。更新成功后 git stash apply 恢复，检查无误前保留备份。' }
                'auth' { Write-Host '先用 git remote -v 核对仓库地址。HTTPS 用 gh auth status 检查账号，登录失效时 gh auth login --web。SSH 检查 ssh -T git@github.com 返回的账号。账号正确仍被拒绝时，检查仓库权限和组织 SSO。' }
                'protected' { Write-Host '不要强推。用 git status 确认本地提交，再用 git switch -c docs-fix 创建新分支，git push -u origin docs-fix 推送，然后 gh pr create 发起审查。若提示其他规则违规，先处理规则中列出的原因。' }
                'actions' { Write-Host '用 gh run list 找到失败的运行编号，再执行 gh run view <编号> --log-failed。先修复第一条失败原因，只有临时网络或服务故障才考虑重试。' }
            }
            Write-Host "模拟练习 / Practice · githelp $Mode"
            return
        }
    }
    if ($Mode -eq 'status') {
        Write-Host 'githelp menu · githelp commit · githelp diagnose · githelp quick'
        $state = @(git --no-optional-locks status --porcelain=v1 --branch --untracked-files=normal 2>$null)
        if ($LASTEXITCODE -ne 0 -or !$state.Count) {
            Write-Host '无法读取仓库 / Repository unavailable · githelp start'
            return
        }
        $head = $state[0]
        $files = @($state | Select-Object -Skip 1)
        Write-Host $head
        $i = 0
        foreach ($file in ($files | Select-Object -First 20)) { $i++; Write-Host "$i. $file" }
        if ($files.Count -gt 20) { Write-Host '… git status' }
        $dir = git rev-parse --absolute-git-dir
        $conflicts = @($files -match '^(DD|AU|UD|UA|DU|AA|UU) ')
        if ($conflicts.Count) { Write-Host ($conflicts -join "`n") }
        $tip = if ((Test-Path "$dir/rebase-merge") -or (Test-Path "$dir/rebase-apply")) {
            '先用 git status 检查。修复冲突后用 git add -- <文件> 暂存，再运行 git rebase --continue。若还有冲突，重复上述步骤。需要放弃变基时先备份手动修改，再用 git rebase --abort。'
        } elseif ($files -match '^(DD|AU|UD|UA|DU|AA|UU) ') {
            '运行 git status 确认操作类型，git diff --name-only --diff-filter=U 列出冲突。逐个编辑并清除冲突标记，git add -- <文件> 后复查 git status。只有合并中且冲突全部解决才用 git merge --continue；变基用 git rebase --continue。'
        } elseif (Test-Path "$dir/MERGE_HEAD") {
            '合并冲突已清除。先 git diff --staged 核对，确认后 git merge --continue。'
        } elseif ($head -match 'HEAD \(no branch\)') {
            '分离头指针 / Detached HEAD · git switch -c rescue'
        } elseif ($files -match '^[AMDRCT]') {
            '已有暂存内容，先 git diff --staged 核对。误加文件用 git restore --staged -- <文件> 保留修改。确认后 githelp commit'
        } elseif ($files.Count) {
            '检查改动 / Review edits · git diff · git add -- <file> · git add -A · githelp commit'
        } elseif ($head -match 'ahead .*behind') {
            '分支已分叉 / Diverged · git log --oneline --left-right "HEAD...@{upstream}" · githelp errors'
        } elseif ($head -match 'behind ') {
            '本地落后 / Behind · git pull --ff-only · githelp sync'
        } elseif ($head -match 'ahead ') {
            '本地领先 / Ahead · git log --oneline "@{upstream}..HEAD" · githelp sync'
        } elseif ($head -notmatch '\.\.\.') {
            '没有跟踪分支 / No upstream · git remote -v · githelp sync'
        } else { '工作区干净 / Clean · githelp menu' }
        Write-Host $tip
        Write-Host '仅本地快照 / Local snapshot · githelp menu · githelp diagnose'
        return
    }
    $topics = @{
        commit = @(
            '提交文件 / Commit'
            '查看状态|Check status|git status'
            '查看未暂存差异|Inspect unstaged edits|git diff'
            '添加全部或单个文件|Stage all or one file|git add -A|git add README.md|git add docs/guide.md|git add .|git add *'
            '检查暂存内容|Review staged changes|git diff --staged'
            '提交文件|Commit files|git commit -m "Update docs"'
            '查看提交历史|Check history|git log --oneline'
        )
        start = @(
            '创建与克隆 / Setup'
            '在空目录初始化|Initialize an empty directory|git init'
            '另一种起点，克隆现有仓库|Alternatively clone a repository|git clone https://github.com/OWNER/REPO.git'
        )
        branch = @(
            '分支管理 / Branches'
            '列出分支|List branches|git branch'
            '创建并切换分支|Create a branch|git switch -c feature'
            '假设已提交修改，切回主分支|After committing switch back|git switch main'
            '合并功能分支|Merge feature|git merge feature'
            '删除已合并分支|Delete merged branch|git branch -d feature'
        )
        sync = @(
            '远端同步 / Remotes'
            '查看远端|Inspect remotes|git remote -v'
            '获取远端更新|Fetch updates|git fetch'
            '仅允许快进拉取，或按本地配置拉取|Fast forward or use configured pull|git pull --ff-only|git pull'
            '首次推送当前功能分支|Publish feature branch|git push -u origin feature'
            '后续推送|Push again|git push'
        )
        undo = @(
            '撤销与恢复 / Independent undo examples'
            '取消暂存，保留修改|Unstage and keep edits|git restore --staged README.md'
            '丢弃未暂存修改，真实操作前先备份|Discard unstaged edits only after backup|git restore README.md'
            '修改未推送的最近提交|Amend unpublished commit|git commit --amend'
            '撤销本地提交，保留暂存内容|Undo local commit and keep index|git reset --soft HEAD~1'
            '反向提交，保留共享历史|Revert shared commit|git revert HEAD'
            '查找丢失提交|Find lost commits|git reflog'
        )
        stash = @(
            '临时保存 / Stash'
            '暂存当前工作进度|Shelve changes|git stash|git stash push -u'
            '查看列表|List entries|git stash list'
            '恢复最近一次|Restore latest|git stash pop'
        )
        tag = @(
            '标签与发布 / Tags and releases'
            '列出标签|List tags|git tag'
            '创建标签|Create tag|git tag v1.0.0'
            '推送单个或全部标签|Push one or all|git push origin v1.0.0|git push --tags'
            '创建发布并生成说明|Publish release with notes|gh release create v1.0.0 --generate-notes'
        )
        history = @(
            '历史追踪 / History'
            '逐行追踪|Inspect authors|git blame README.md'
            '查看文件修改历史|File history|git log -p README.md'
            '比较最近两次提交|Compare commits|git diff HEAD~1 HEAD'
        )
        github = @(
            '登录与仓库 / GitHub CLI'
            '检查登录状态，不要输入密码或令牌|Check login without sharing secrets|gh auth status'
            '通过浏览器授权|Browser sign-in|gh auth login --web'
            '创建私有仓库|Create private repository|gh repo create demo --private'
            '查看仓库|View repository|gh repo view OWNER/REPO'
        )
        fork = @(
            '参与开源 / Forks'
            '派生并克隆仓库|Fork and clone|gh repo fork OWNER/REPO --clone'
            '进入副本后查看上游|Check upstream in cloned directory|git remote -v'
            '同步自己的派生仓库|Sync your fork|gh repo sync ME/REPO'
        )
        issue = @(
            '问题管理 / Issues'
            '列出问题|List issues|gh issue list'
            '查看问题|View issue|gh issue view 12'
            '新建问题|Create issue|gh issue create --title "Bug" --body "Steps"'
            '评论|Comment|gh issue comment 12 --body "Confirmed"'
            '解决后关闭|Close resolved issue|gh issue close 12'
            '重新打开|Reopen|gh issue reopen 12'
        )
        pr = @(
            '拉取请求 / Pull requests'
            '从已推送的功能分支创建请求|Create PR from published branch|gh pr create --base main --head feature --title "Docs" --body "Update docs"'
            '列出请求|List PRs|gh pr list'
            '查看请求|Inspect PR|gh pr view 23'
            '检查差异|Review changes|gh pr diff 23'
            '检出请求|Check out PR|gh pr checkout 23'
            '评审他人的请求|Review another PR|gh pr review 23 --comment --body "Please add tests"'
            '查看检查结果|Check results|gh pr checks 23'
            '通过审查且有权限后合并|Merge after approval|gh pr merge 23 --squash'
        )
        actions = @(
            '自动化与检查 / Actions'
            '查看工作流|List workflows|gh workflow list'
            '查看近期运行|List runs|gh run list'
            '查看失败日志|Inspect failures|gh run view 123 --log-failed'
            '确认是临时故障后重试|Retry transient failures|gh run rerun 123 --failed'
        )
        errors = @(
            '推送被拒绝 / non-fast-forward'
            '远端有新提交，先确认工作区干净|Check for local edits first|git status'
            '获取远端历史|Fetch remote history|git fetch origin'
            '检查差异，假设当前为允许直接推送的 main|Compare local and remote main|git log --oneline --left-right HEAD...origin/main'
            '双方都有新提交，合并远端改动|Both diverged, merge remote changes|git merge origin/main'
            '合并成功且测试通过后再推送|Push after successful merge and tests|git push origin main'
        )
        conflict = @(
            '合并冲突 / CONFLICT'
            '定位冲突文件|Find conflicted files|git status'
            '查看冲突|Inspect conflict|git diff'
            '编辑 README.md，保留正确内容并清除冲突标记后暂存|After resolving markers stage the file|git add README.md'
            '检查暂存区是否仍有冲突标记|Check staged conflict markers|git diff --cached --check'
            '确认已解决后继续，或放弃本次合并|Continue or abort merge|git merge --continue|git merge --abort'
        )
        blocked = @(
            '本地修改阻止拉取 / Local changes would be overwritten'
            '检查本地改动|Inspect local changes|git status'
            '保存含未跟踪文件的改动|Shelve untracked files too|git stash push -u'
            '快进更新|Fast forward|git pull --ff-only'
            '恢复改动并保留备份，冲突时先解决|Reapply and keep backup|git stash apply'
        )
        auth = @(
            '认证失败或权限不足 / Authentication failed or 403'
            '核对仓库地址|Verify remote URL|git remote -v'
            '核对当前账号|Check account|gh auth status'
            '登录失效时重新授权，权限不足需联系维护者|Reauthenticate or ask maintainer for access|gh auth login --web'
            '为 HTTPS 配置凭据助手|Configure HTTPS credentials|gh auth setup-git'
        )
        protected = @(
            '受保护分支拒绝推送 / Protected branch'
            '从本地提交创建新分支|Branch from local commits|git switch -c docs-fix'
            '推送新分支|Publish branch|git push -u origin docs-fix'
            '发起审查请求|Request review|gh pr create --base main --head docs-fix'
        )
        rebase = @(
            '变基冲突 / Rebase conflict'
            '检查变基状态|Inspect rebase|git status'
            '手动修复冲突后暂存|Stage resolved file|git add README.md'
            '继续或放弃变基|Continue or abort|git rebase --continue|git rebase --abort'
        )
    }
    if (!$topics.ContainsKey($Mode)) {
        foreach ($key in ($topics.Keys | Sort-Object)) { Write-Host "githelp $key  $($topics[$key][0])" }
        return
    }
    $steps = $topics[$Mode]
    Write-Host $steps[0]
    if ($zh) { Write-Host '模拟练习，不执行。照着输入任一示例，q 退出。' }
    else { Write-Host 'Simulation only. Type one shown command, q exits.' }
    foreach ($row in $steps[1..($steps.Count-1)]) {
        $cn, $en, $answers = $row -split '\|'
        if ($zh) { Write-Host $cn } else { Write-Host $en }
        if ($row.Contains('git add -A|')) {
            Write-Host "1. README.md`n2. docs/guide.md"
            Write-Host '全部 / All: git add -A    单个 / One: git add README.md'
        } else { Write-Host ($answers -join '  /  ') }
        while ($true) {
            $prompt = if ($zh) { '请输入指令：' } else { 'Enter command: ' }
            Write-Host $prompt -NoNewline
            $line = [Console]::ReadLine()
            if ($null -eq $line -or $line.Trim() -eq 'q') { return }
            if ($line.Trim() -cin @($answers)) { Write-Host 'OK'; break }
            Write-Host ($answers -join '  /  ')
        }
    }
    Write-Host '练习完成 / Complete · githelp menu'
}

function Show-GitQuickReference {
    if ((Get-UICulture).Name -match '^zh') {
        $lines = @(
            '常用 Git 操作速查（只读命令与常规操作；别名 gs/gd/gl/lg 见 devhelp）'
            ''
            '── 起步 ──────────────────────────────'
            '  git init                        当前目录初始化仓库'
            '  git clone <url>                 克隆远端仓库'
            '  git status                      查看工作区状态'
            '  git log --oneline               简短提交历史'
            ''
            '── 日常提交 ──────────────────────────'
            '  git add <file>                  暂存指定文件'
            '  git add -A                      暂存全部改动（含删除）'
            '  git commit -m "说明"             提交已暂存的改动'
            '  git diff                        未暂存的改动'
            '  git diff --staged               已暂存的改动'
            ''
            '── 分支 ──────────────────────────────'
            '  git branch                      列出本地分支'
            '  git switch <分支>                切换分支'
            '  git switch -c <分支>             新建并切换分支'
            '  git merge <分支>                 合并指定分支到当前分支'
            '  git branch -d <分支>             删除已合并的分支'
            ''
            '── 远端 ──────────────────────────────'
            '  git remote -v                   查看远端地址'
            '  git fetch                        拉取远端更新（不合并）'
            '  git pull                        拉取并合并当前分支'
            '  git push                        推送当前分支'
            '  git push -u origin <分支>        首次推送并建立跟踪'
            ''
            '── 撤销与找回 ─────────────────────────'
            '  git restore <file>              丢弃工作区改动'
            '  git restore --staged <file>     取消暂存（保留改动）'
            '  git commit --amend              修改最近一次提交'
            '  git revert <提交>                生成反向提交（安全撤销）'
            '  git reset --soft HEAD~1         撤销上次提交（保留改动）'
            '  git reflog                      查看所有 HEAD 记录（救命用）'
            ''
            '── 暂存现场 ───────────────────────────'
            '  git stash                       收起当前改动'
            '  git stash pop                   恢复最近收起的改动'
            '  git stash list                  查看暂存列表'
            ''
            '── 标签 ──────────────────────────────'
            '  git tag                         列出标签'
            '  git tag <名字>                   新建标签'
            '  git push --tags                 推送标签'
            ''
            '── 排查 ──────────────────────────────'
            '  git blame <file>                按行查看最后修改者'
            '  git log -p <file>               查看文件逐次改动'
            '  git diff <提交1> <提交2>         比较两个提交'
        )
    } else {
        $lines = @(
            'Common Git operations (read-only commands and routine work; aliases gs/gd/gl/lg in devhelp)'
            ''
            '── Start ──────────────────────────────'
            '  git init                        Initialize a repository here'
            '  git clone <url>                 Clone a remote repository'
            '  git status                      Show working tree status'
            '  git log --oneline               Short commit history'
            ''
            '── Everyday commits ───────────────────'
            '  git add <file>                  Stage a file'
            '  git add -A                      Stage all changes (incl. deletions)'
            '  git commit -m "message"         Commit staged changes'
            '  git diff                        Unstaged changes'
            '  git diff --staged               Staged changes'
            ''
            '── Branches ───────────────────────────'
            '  git branch                      List local branches'
            '  git switch <branch>             Switch branch'
            '  git switch -c <branch>          Create and switch branch'
            '  git merge <branch>              Merge a branch into the current one'
            '  git branch -d <branch>          Delete a merged branch'
            ''
            '── Remotes ────────────────────────────'
            '  git remote -v                   Show remote URLs'
            '  git fetch                       Download remote updates (no merge)'
            '  git pull                        Fetch and merge the current branch'
            '  git push                        Push the current branch'
            '  git push -u origin <branch>     First push, set upstream'
            ''
            '── Undo and recovery ──────────────────'
            '  git restore <file>              Discard working tree changes'
            '  git restore --staged <file>     Unstage (keep changes)'
            '  git commit --amend              Fix the last commit'
            '  git revert <commit>             Safe undo via reverse commit'
            '  git reset --soft HEAD~1         Undo last commit (keep changes)'
            '  git reflog                      HEAD history (lifesaver)'
            ''
            '── Stash ──────────────────────────────'
            '  git stash                       Put changes away'
            '  git stash pop                   Restore the latest stash'
            '  git stash list                  List stashes'
            ''
            '── Tags ───────────────────────────────'
            '  git tag                         List tags'
            '  git tag <name>                  Create a tag'
            '  git push --tags                 Push tags'
            ''
            '── Investigate ────────────────────────'
            '  git blame <file>                Last change per line'
            '  git log -p <file>               File change history'
            '  git diff <c1> <c2>              Compare two commits'
        )
    }
    $lines | ForEach-Object { Write-Host $_ }
}

function ghmanual_path {
    if ($env:NEWWINDOWSEVN_DOCS -and (Test-Path -LiteralPath (Join-Path $env:NEWWINDOWSEVN_DOCS 'GITHUB_MANUAL.md'))) {
        return (Join-Path $env:NEWWINDOWSEVN_DOCS 'GITHUB_MANUAL.md')
    }
    $root = & git rev-parse --show-toplevel 2>$null
    if ($LASTEXITCODE -eq 0 -and $root) {
        $candidate = Join-Path ($root | Select-Object -First 1) 'docs/GITHUB_MANUAL.md'
        if (Test-Path -LiteralPath $candidate) { return $candidate }
    }
    foreach ($dir in @((Join-Path $HOME '.config/powershell7-dev-kit/docs'), (Join-Path $HOME '.config/yazi/docs'))) {
        $candidate = Join-Path $dir 'GITHUB_MANUAL.md'
        if (Test-Path -LiteralPath $candidate) { return $candidate }
    }
    return $null
}

# ghhelp            read the manual with Glow (markdown), falling back to Neovim
# ghhelp nvim       open it in Neovim; ghhelp pdf/docx/html  open the exported copy
function ghhelp {
    param([string]$Mode)
    $zh = (Get-UICulture).Name -match '^zh'
    $manual = ghmanual_path
    if (-not $manual) {
        if ($zh) {
            Write-Warning '未找到 GITHUB_MANUAL.md（未部署且不在仓库内）。在线版: https://docs.github.com'
        } else {
            Write-Warning 'GITHUB_MANUAL.md not found (not deployed and not inside the repo). Online: https://docs.github.com'
        }
        return
    }
    switch ($Mode) {
        { $_ -in 'nvim', 'vi', 'edit' } { & nvim $manual; return }
        { $_ -in 'pdf', 'docx', 'html' } {
            $export = Join-Path (Split-Path -Parent $manual) ('export/GITHUB_MANUAL.' + $Mode)
            if (Test-Path -LiteralPath $export) {
                Start-Process $export
            } elseif ($zh) {
                Write-Warning ('尚未生成 ' + $Mode + ' 版本：在仓库内运行 scripts/Build-Manuals.ps1')
            } else {
                Write-Warning ($Mode + ' export not generated yet: run scripts/Build-Manuals.ps1 in the repo')
            }
            return
        }
    }
    if (Get-Command glow -ErrorAction SilentlyContinue) {
        # Glow streams UTF-8; align the console so Chinese renders on GBK code pages too.
        $previousEncoding = [Console]::OutputEncoding
        try {
            [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
            if (-not [Console]::IsOutputRedirected -and ($env:PAGER -or (Get-Command less -CommandType Application -ErrorAction SilentlyContinue))) {
                & glow -p $manual 2>$null
                if ($LASTEXITCODE -eq 0) { return }
            }
            & glow $manual
        } finally {
            [Console]::OutputEncoding = $previousEncoding
        }
    } elseif (Get-Command nvim -ErrorAction SilentlyContinue) {
        & nvim $manual
    } else {
        Get-Content -LiteralPath $manual
    }
}
