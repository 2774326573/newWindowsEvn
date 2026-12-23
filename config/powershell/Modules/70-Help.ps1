# Help functions follow the system UI language: Chinese for zh*, English otherwise.
function devhelp {
    param([string]$Mode = 'quick', [string]$Lesson)
    if ($Mode -in 'learn','tutorial') {
        $helper = Join-Path $PSScriptRoot '../devlearn.py'
        if (!(Test-Path $helper)) { $helper = Join-Path $PSScriptRoot '../../../scripts/devlearn.py' }
        if (!(Test-Path $helper)) { Write-Host '缺少 devlearn.py，请重新部署最新配置。'; return }
        $py = Get-Command python -ErrorAction SilentlyContinue
        if (!$py) { $py = Get-Command python3 -ErrorAction SilentlyContinue }
        if (!$py) { Write-Host '找不到 Python。'; return }
        if ($Lesson) { & $py.Source -I -X utf8 $helper $Lesson }
        else { & $py.Source -I -X utf8 $helper }
        return
    }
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
            '  devhelp learn       环境引导课程（步进、验证和进度）'
            '  devhelp             显示这份快捷键速查'
            '  githelp             Git 实战 / githelp course 完整教程'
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
            '  devhelp learn       Guided environment course'
            '  devhelp             Show these shortcuts'
            '  githelp             Git practice / githelp course full tutorial'
            '  ghhelp [nvim|pdf]   GitHub manual (Glow render / nvim / open export)'
        )
    }
    $lines | ForEach-Object { Write-Host $_ }
}

function githelp {
    param([string]$Mode = 'home', [string]$CommandLine)
    $helper = Join-Path $PSScriptRoot '../githelp.py'
    if (!(Test-Path $helper)) { $helper = Join-Path $PSScriptRoot '../../../scripts/githelp.py' }
    if ($Mode -in 'home','menu','run','status','diagnose','collab','lab','course') {
        if (!(Test-Path $helper)) {
            Write-Host "找不到 githelp.py：$helper"
            return
        }
        $py = Get-Command python -ErrorAction SilentlyContinue
        if (!$py) { $py = Get-Command python3 -ErrorAction SilentlyContinue }
        if (!$py) {
            Write-Host '找不到 python，请先安装 Python 并确认在 PATH 中。'
            return
        }
        switch ($Mode) {
            'home'     { & $py.Source -I -X utf8 $helper }
            'menu'     { & $py.Source -I -X utf8 $helper }
            'status'   { & $py.Source -I -X utf8 $helper --status }
            'diagnose' { & $py.Source -I -X utf8 $helper --diagnose }
            'collab'   { & $py.Source -I -X utf8 $helper --collab }
            'course' {
                if ($CommandLine) { & $py.Source -I -X utf8 $helper --course $CommandLine }
                else { & $py.Source -I -X utf8 $helper --course }
            }
            'lab' {
                if ($CommandLine) { & $py.Source -I -X utf8 $helper --lab $CommandLine }
                else { & $py.Source -I -X utf8 $helper --lab }
            }
            'run' {
                if ($CommandLine) { & $py.Source -I -X utf8 $helper --once $CommandLine }
                else { & $py.Source -I -X utf8 $helper }
            }
        }
        return
    }
    $zh = (Get-UICulture).Name -match '^zh'
    if ($Mode -eq 'quick') { Show-GitQuickReference; return }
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
