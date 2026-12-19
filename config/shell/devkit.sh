# Sourced by Bash/Zsh only; no network or background jobs at startup.
if [ "${GITHELP_ONLY:-0}" != 1 ]; then
export PATH="$HOME/.local/bin:$PATH"
export EDITOR=nvim
v() { nvim "$@"; }
lg() { lazygit "$@"; }
gs() { git status --short --branch "$@"; }
gd() { git diff "$@"; }
gl() { git log --oneline --decorate -n 12 "$@"; }
catp() { if command -v bat >/dev/null 2>&1; then bat "$@"; else batcat "$@"; fi; }
y() {
    local tmp next result
    tmp="$(mktemp)" || return
    yazi "$@" --cwd-file="$tmp"; result=$?
    next="$(cat "$tmp")"
    rm -f -- "$tmp"
    if [ -n "$next" ] && [ -d "$next" ]; then cd -- "$next" || return; fi
    return "$result"
}
ff() { local chosen; chosen="$(rg --files --hidden -g '!**/.git/**' | fzf)" && [ -n "$chosen" ] && nvim -- "$chosen"; }
if command -v zoxide >/dev/null 2>&1; then
    if [ -n "${ZSH_VERSION:-}" ]; then eval "$(zoxide init zsh)"; else eval "$(zoxide init bash)"; fi
fi
fi
# Help text follows the shell locale: Chinese for zh*, English otherwise.
devkit_zh() { case "${LC_ALL:-${LANG:-}}" in zh*) return 0 ;; *) return 1 ;; esac; }
devhelp() {
    if devkit_zh; then
        cat <<'EOF'
Bash/Zsh + Neovim 工作流
  y                   Yazi 文件管理（悬停预览，O 默认程序 / o 选程序打开）
  v [file]            Neovim 编辑
  ff                  fzf 搜文件并用 Neovim 打开
  z <关键字>           跳到去过的目录（zoxide）
  gs / gd / gl        Git 状态 / 差异 / 简短日志
  catp                语法高亮文本预览
  githelp             Git 交互练习 / githelp quick 速查
  ghhelp [nvim|pdf]   GitHub 使用手册（Glow 渲染 / nvim / 打开导出版）
  devhelp             显示这份快捷键速查
EOF
    else
        cat <<'EOF'
Bash/Zsh + Neovim workflow
  y                   Yazi file manager (hover to preview, O default app / o pick opener)
  v [file]            Neovim editing
  ff                  fzf file search, open in Neovim
  z <keyword>         Jump to a visited directory (zoxide)
  gs / gd / gl        Git status / diff / short log
  catp                Syntax-highlighted text preview
  githelp             Git practice / githelp quick
  ghhelp [nvim|pdf]   GitHub manual (Glow render / nvim / open export)
  devhelp             Show these shortcuts
EOF
    fi
}
githelp() {
    local mode="${1:-home}" lang=en problem snapshot choice topic helper show_menu=1
    if devkit_zh; then lang=zh; fi
    case "$mode" in
        home)
            while true; do
                if [ "$show_menu" = 1 ]; then echo '1  查看仓库状态    2  真实执行与自动诊断    3  模拟练习    4  命令速查    q  退出'; fi
                show_menu=1
                printf '请输入编号、q 或 git / gh 指令（真实执行）：'
                read -r choice || return 0
                case "$choice" in
                    1) githelp status; show_menu=0 ;;
                    2) githelp run ;;
                    3) githelp menu
                       printf '输入主题名（如 commit），q 返回：'
                       read -r topic || return 0
                       case "$topic" in ''|q|run|home|diagnose) ;; *) githelp "$topic" ;; esac ;;
                    4) githelp quick ;;
                    q|Q) return 0 ;;
                    git|gh|git[[:space:]]*|gh[[:space:]]*) githelp run --once "$choice"; show_menu=0 ;;
                    *) echo '请输入 1–4、q 或完整的 git / gh 指令' ;;
                esac
            done ;;
        run)
            shift
            helper="${XDG_CONFIG_HOME:-$HOME/.config}/powershell7-dev-kit/githelp.py"
            if command -v python3 >/dev/null 2>&1; then python3 -I -X utf8 "$helper" "$@"
            else python -I -X utf8 "$helper" "$@"; fi ;;
        quick) githelp_quick ;;
        status)
            echo 'githelp menu · githelp commit · githelp diagnose · githelp quick'
            snapshot="$(git --no-optional-locks status -sb 2>/dev/null)" || { echo 'Repository unavailable · githelp start'; return; }
            printf '%s\n' "$snapshot" | head -21
            if [ -d "$(git rev-parse --git-path rebase-merge)" ] || [ -d "$(git rev-parse --git-path rebase-apply)" ]; then
                echo '先用 git status 检查。修复冲突后用 git add -- <文件> 暂存，再运行 git rebase --continue。若还有冲突，重复上述步骤。需要放弃变基时先备份手动修改，再用 git rebase --abort。'
            elif printf '%s\n' "$snapshot" | grep -Eq '^(DD|AU|UD|UA|DU|AA|UU) '; then
                echo '运行 git status 确认操作类型，git diff --name-only --diff-filter=U 列出冲突。逐个编辑并清除冲突标记，git add -- <文件> 后复查 git status。只有合并中且冲突全部解决才用 git merge --continue；变基用 git rebase --continue。'
            elif [ -f "$(git rev-parse --git-path MERGE_HEAD)" ]; then
                echo 'git diff --staged → 确认后 git merge --continue'
            else
                case "$snapshot" in
                    *$'\n'*) echo 'git diff · git diff --staged · githelp commit' ;;
                    *ahead*behind*) echo 'githelp errors' ;;
                    *behind*) echo 'git pull --ff-only · githelp sync' ;;
                    *) echo 'githelp sync' ;;
                esac
            fi ;;
        diagnose)
            echo '粘贴一行报错，去掉密码、令牌和私有地址 / Paste one redacted error line'
            read -r problem || return
            if printf '%s\n' "$problem" | grep -Eiq 'rebase.*conflict|could not apply'; then echo '先用 git status 检查。修复冲突后用 git add -- <文件> 暂存，再运行 git rebase --continue。若还有冲突，重复上述步骤。需要放弃变基时先备份手动修改，再用 git rebase --abort。'
            elif printf '%s\n' "$problem" | grep -Eiq 'conflict|unmerged|needs merge'; then echo '运行 git status 确认操作类型，git diff --name-only --diff-filter=U 列出冲突。逐个编辑并清除冲突标记，git add -- <文件> 后复查 git status。只有合并中且冲突全部解决才用 git merge --continue；变基用 git rebase --continue。'
            elif printf '%s\n' "$problem" | grep -Eiq 'protected branch|gh006|gh013'; then echo '不要强推。用 git status 确认本地提交，再用 git switch -c docs-fix 创建新分支，git push -u origin docs-fix 推送，然后 gh pr create 发起审查。若提示其他规则违规，先处理规则中列出的原因。'
            elif printf '%s\n' "$problem" | grep -Eiq 'non-fast-forward|fetch first'; then echo '推送被拒。先运行 git status。若有改动，先提交或保存。工作区干净后运行 git fetch，再用 git status -sb 判断。仅落后可用 git pull --ff-only，已分叉先用 git log --oneline --left-right "HEAD...@{upstream}" 检查，勿强推。'
            elif printf '%s\n' "$problem" | grep -Eiq 'would be overwritten|unstaged changes'; then echo '用 git status 查看改动。需要保留时可先 git stash push -u，确认保存成功后再 git pull --ff-only。更新成功后 git stash apply 恢复，检查无误前保留备份。'
            elif printf '%s\n' "$problem" | grep -Eiq 'authentication failed|permission denied|403|permission to|repository not found'; then echo '先用 git remote -v 核对仓库地址。HTTPS 用 gh auth status 检查账号，登录失效时 gh auth login --web。SSH 检查 ssh -T git@github.com 返回的账号。账号正确仍被拒绝时，检查仓库权限和组织 SSO。'
            elif printf '%s\n' "$problem" | grep -Eiq 'checks failed|workflow failed|process completed with exit code'; then echo '用 gh run list 找到失败的运行编号，再执行 gh run view <编号> --log-failed。先修复第一条失败原因，只有临时网络或服务故障才考虑重试。'
            else echo '未识别 / Unknown error · git status'; fi ;;
        commit)
            echo '提交文件 / Commit · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '查看状态' 'Check status' 'git status' || return 0
            githelp_step '查看未暂存差异' 'Inspect unstaged edits' 'git diff' || return 0
            githelp_step '添加全部或单个文件' 'Stage all or one file' 'git add -A' 'git add README.md' 'git add docs/guide.md' 'git add .' 'git add *' || return 0
            githelp_step '检查暂存内容' 'Review staged changes' 'git diff --staged' || return 0
            githelp_step '提交文件' 'Commit files' 'git commit -m "Update docs"' || return 0
            githelp_step '查看提交历史' 'Check history' 'git log --oneline' || return 0 ;;
        start)
            echo '创建与克隆 / Setup · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '在空目录初始化' 'Initialize an empty directory' 'git init' || return 0
            githelp_step '另一种起点，克隆现有仓库' 'Alternatively clone a repository' 'git clone https://github.com/OWNER/REPO.git' || return 0 ;;
        branch)
            echo '分支管理 / Branches · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '列出分支' 'List branches' 'git branch' || return 0
            githelp_step '创建并切换分支' 'Create a branch' 'git switch -c feature' || return 0
            githelp_step '假设已提交修改，切回主分支' 'After committing switch back' 'git switch main' || return 0
            githelp_step '合并功能分支' 'Merge feature' 'git merge feature' || return 0
            githelp_step '删除已合并分支' 'Delete merged branch' 'git branch -d feature' || return 0 ;;
        sync)
            echo '远端同步 / Remotes · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '查看远端' 'Inspect remotes' 'git remote -v' || return 0
            githelp_step '获取远端更新' 'Fetch updates' 'git fetch' || return 0
            githelp_step '仅允许快进拉取，或按本地配置拉取' 'Fast forward or use configured pull' 'git pull --ff-only' 'git pull' || return 0
            githelp_step '首次推送当前功能分支' 'Publish feature branch' 'git push -u origin feature' || return 0
            githelp_step '后续推送' 'Push again' 'git push' || return 0 ;;
        undo)
            echo '撤销与恢复 / Independent undo examples · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '取消暂存，保留修改' 'Unstage and keep edits' 'git restore --staged README.md' || return 0
            githelp_step '丢弃未暂存修改，真实操作前先备份' 'Discard unstaged edits only after backup' 'git restore README.md' || return 0
            githelp_step '修改未推送的最近提交' 'Amend unpublished commit' 'git commit --amend' || return 0
            githelp_step '撤销本地提交，保留暂存内容' 'Undo local commit and keep index' 'git reset --soft HEAD~1' || return 0
            githelp_step '反向提交，保留共享历史' 'Revert shared commit' 'git revert HEAD' || return 0
            githelp_step '查找丢失提交' 'Find lost commits' 'git reflog' || return 0 ;;
        stash)
            echo '临时保存 / Stash · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '暂存当前工作进度' 'Shelve changes' 'git stash' 'git stash push -u' || return 0
            githelp_step '查看列表' 'List entries' 'git stash list' || return 0
            githelp_step '恢复最近一次' 'Restore latest' 'git stash pop' || return 0 ;;
        tag)
            echo '标签与发布 / Tags and releases · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '列出标签' 'List tags' 'git tag' || return 0
            githelp_step '创建标签' 'Create tag' 'git tag v1.0.0' || return 0
            githelp_step '推送单个或全部标签' 'Push one or all' 'git push origin v1.0.0' 'git push --tags' || return 0
            githelp_step '创建发布并生成说明' 'Publish release with notes' 'gh release create v1.0.0 --generate-notes' || return 0 ;;
        history)
            echo '历史追踪 / History · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '逐行追踪' 'Inspect authors' 'git blame README.md' || return 0
            githelp_step '查看文件修改历史' 'File history' 'git log -p README.md' || return 0
            githelp_step '比较最近两次提交' 'Compare commits' 'git diff HEAD~1 HEAD' || return 0 ;;
        github)
            echo '登录与仓库 / GitHub CLI · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '检查登录状态，不要输入密码或令牌' 'Check login without sharing secrets' 'gh auth status' || return 0
            githelp_step '通过浏览器授权' 'Browser sign-in' 'gh auth login --web' || return 0
            githelp_step '创建私有仓库' 'Create private repository' 'gh repo create demo --private' || return 0
            githelp_step '查看仓库' 'View repository' 'gh repo view OWNER/REPO' || return 0 ;;
        fork)
            echo '参与开源 / Forks · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '派生并克隆仓库' 'Fork and clone' 'gh repo fork OWNER/REPO --clone' || return 0
            githelp_step '进入副本后查看上游' 'Check upstream in cloned directory' 'git remote -v' || return 0
            githelp_step '同步自己的派生仓库' 'Sync your fork' 'gh repo sync ME/REPO' || return 0 ;;
        issue)
            echo '问题管理 / Issues · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '列出问题' 'List issues' 'gh issue list' || return 0
            githelp_step '查看问题' 'View issue' 'gh issue view 12' || return 0
            githelp_step '新建问题' 'Create issue' 'gh issue create --title "Bug" --body "Steps"' || return 0
            githelp_step '评论' 'Comment' 'gh issue comment 12 --body "Confirmed"' || return 0
            githelp_step '解决后关闭' 'Close resolved issue' 'gh issue close 12' || return 0
            githelp_step '重新打开' 'Reopen' 'gh issue reopen 12' || return 0 ;;
        pr)
            echo '拉取请求 / Pull requests · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '从已推送的功能分支创建请求' 'Create PR from published branch' 'gh pr create --base main --head feature --title "Docs" --body "Update docs"' || return 0
            githelp_step '列出请求' 'List PRs' 'gh pr list' || return 0
            githelp_step '查看请求' 'Inspect PR' 'gh pr view 23' || return 0
            githelp_step '检查差异' 'Review changes' 'gh pr diff 23' || return 0
            githelp_step '检出请求' 'Check out PR' 'gh pr checkout 23' || return 0
            githelp_step '评审他人的请求' 'Review another PR' 'gh pr review 23 --comment --body "Please add tests"' || return 0
            githelp_step '查看检查结果' 'Check results' 'gh pr checks 23' || return 0
            githelp_step '通过审查且有权限后合并' 'Merge after approval' 'gh pr merge 23 --squash' || return 0 ;;
        actions)
            echo '自动化与检查 / Actions · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '查看工作流' 'List workflows' 'gh workflow list' || return 0
            githelp_step '查看近期运行' 'List runs' 'gh run list' || return 0
            githelp_step '查看失败日志' 'Inspect failures' 'gh run view 123 --log-failed' || return 0
            githelp_step '确认是临时故障后重试' 'Retry transient failures' 'gh run rerun 123 --failed' || return 0 ;;
        errors)
            echo '推送被拒绝 / non-fast-forward · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '远端有新提交，先确认工作区干净' 'Check for local edits first' 'git status' || return 0
            githelp_step '获取远端历史' 'Fetch remote history' 'git fetch origin' || return 0
            githelp_step '检查差异，假设当前为允许直接推送的 main' 'Compare local and remote main' 'git log --oneline --left-right HEAD...origin/main' || return 0
            githelp_step '双方都有新提交，合并远端改动' 'Both diverged, merge remote changes' 'git merge origin/main' || return 0
            githelp_step '合并成功且测试通过后再推送' 'Push after successful merge and tests' 'git push origin main' || return 0 ;;
        conflict)
            echo '合并冲突 / CONFLICT · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '定位冲突文件' 'Find conflicted files' 'git status' || return 0
            githelp_step '查看冲突' 'Inspect conflict' 'git diff' || return 0
            githelp_step '编辑 README.md，保留正确内容并清除冲突标记后暂存' 'After resolving markers stage the file' 'git add README.md' || return 0
            githelp_step '检查暂存区是否仍有冲突标记' 'Check staged conflict markers' 'git diff --cached --check' || return 0
            githelp_step '确认已解决后继续，或放弃本次合并' 'Continue or abort merge' 'git merge --continue' 'git merge --abort' || return 0 ;;
        blocked)
            echo '本地修改阻止拉取 / Local changes would be overwritten · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '检查本地改动' 'Inspect local changes' 'git status' || return 0
            githelp_step '保存含未跟踪文件的改动' 'Shelve untracked files too' 'git stash push -u' || return 0
            githelp_step '快进更新' 'Fast forward' 'git pull --ff-only' || return 0
            githelp_step '恢复改动并保留备份，冲突时先解决' 'Reapply and keep backup' 'git stash apply' || return 0 ;;
        auth)
            echo '认证失败或权限不足 / Authentication failed or 403 · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '核对仓库地址' 'Verify remote URL' 'git remote -v' || return 0
            githelp_step '核对当前账号' 'Check account' 'gh auth status' || return 0
            githelp_step '登录失效时重新授权，权限不足需联系维护者' 'Reauthenticate or ask maintainer for access' 'gh auth login --web' || return 0
            githelp_step '为 HTTPS 配置凭据助手' 'Configure HTTPS credentials' 'gh auth setup-git' || return 0 ;;
        protected)
            echo '受保护分支拒绝推送 / Protected branch · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '从本地提交创建新分支' 'Branch from local commits' 'git switch -c docs-fix' || return 0
            githelp_step '推送新分支' 'Publish branch' 'git push -u origin docs-fix' || return 0
            githelp_step '发起审查请求' 'Request review' 'gh pr create --base main --head docs-fix' || return 0 ;;
        rebase)
            echo '变基冲突 / Rebase conflict · 模拟练习，不执行 / Simulation only · q 退出'
            githelp_step '检查变基状态' 'Inspect rebase' 'git status' || return 0
            githelp_step '手动修复冲突后暂存' 'Stage resolved file' 'git add README.md' || return 0
            githelp_step '继续或放弃变基' 'Continue or abort' 'git rebase --continue' 'git rebase --abort' || return 0 ;;
        *) cat <<'EOF'
githelp commit  提交文件 / Commit
githelp start  创建与克隆 / Setup
githelp branch  分支管理 / Branches
githelp sync  远端同步 / Remotes
githelp undo  撤销与恢复 / Independent undo examples
githelp stash  临时保存 / Stash
githelp tag  标签与发布 / Tags and releases
githelp history  历史追踪 / History
githelp github  登录与仓库 / GitHub CLI
githelp fork  参与开源 / Forks
githelp issue  问题管理 / Issues
githelp pr  拉取请求 / Pull requests
githelp actions  自动化与检查 / Actions
githelp errors  推送被拒绝 / non-fast-forward
githelp conflict  合并冲突 / CONFLICT
githelp blocked  本地修改阻止拉取 / Local changes would be overwritten
githelp auth  认证失败或权限不足 / Authentication failed or 403
githelp protected  受保护分支拒绝推送 / Protected branch
githelp rebase  变基冲突 / Rebase conflict
EOF
        ;;
    esac
}

githelp_step() {
    local line answer label="$2" prompt='Enter command: '
    if [ "$lang" = zh ]; then label="$1"; prompt='请输入指令： '; fi
    shift 2
    printf '%s\n' "$label"
    if [ "$1" = 'git add -A' ]; then
        printf '1. README.md\n2. docs/guide.md\n全部 / All: git add -A    单个 / One: git add README.md\n'
    else printf '%s\n' "$@"; fi
    while true; do
        printf '%s' "$prompt"
        read -r line || return 1
        case "$line" in q|Q) return 1 ;; esac
        for answer in "$@"; do
            if [ "$line" = "$answer" ]; then echo OK; return 0; fi
        done
        printf '%s\n' "$@"
    done
}

githelp_quick() {
    if devkit_zh; then
        cat <<'EOF'
常用 Git 操作速查（只读命令与常规操作）
  git init / clone <url>          初始化 / 克隆仓库
  git status / log --oneline      状态 / 简短历史
  git add <file> / -A             暂存指定 / 全部改动
  git commit -m "说明"             提交
  git diff [--staged]             改动差异 [已暂存]
  git switch <分支> [-c]           切换 [新建并切换] 分支
  git merge <分支> / branch -d     合并 / 删除已合并分支
  git fetch / pull / push         拉取不合并 / 拉取合并 / 推送
  git push -u origin <分支>        首次推送并建立跟踪
  git restore <file> [--staged]   丢弃工作区 [取消暂存]
  git commit --amend              修改最近一次提交
  git revert <提交> / reflog      安全撤销 / HEAD 历史救命
  git stash [pop|list]            收起 / 恢复 / 列出现场
  git tag [名字] / git push --tags   标签
  git blame / log -p <file>       逐行 / 逐次追溯
EOF
    else
        cat <<'EOF'
Common Git operations (read-only commands and routine work)
  git init / clone <url>          Initialize / clone a repository
  git status / log --oneline      Status / short history
  git add <file> / -A             Stage one / all changes
  git commit -m "message"         Commit
  git diff [--staged]             Changes [staged]
  git switch <branch> [-c]        Switch [create and switch] branch
  git merge <branch> / branch -d  Merge / delete merged branch
  git fetch / pull / push         Download / pull-merge / push
  git push -u origin <branch>     First push, set upstream
  git restore <file> [--staged]   Discard worktree [unstage]
  git commit --amend              Fix the last commit
  git revert <commit> / reflog    Safe undo / HEAD history lifesaver
  git stash [pop|list]            Stash / restore / list changes
  git tag [name] / git push --tags  Tags
  git blame / log -p <file>       Per-line / per-change history
EOF
    fi
}

# Locate the GitHub manual: env override → git root above → deployed copy.
ghmanual_path() {
    local dir
    if [ -n "${NEWWINDOWSEVN_DOCS:-}" ] && [ -f "${NEWWINDOWSEVN_DOCS%/}/GITHUB_MANUAL.md" ]; then
        printf '%s\n' "${NEWWINDOWSEVN_DOCS%/}/GITHUB_MANUAL.md"
        return 0
    fi
    dir="$(git rev-parse --show-toplevel 2>/dev/null)"
    if [ -n "$dir" ] && [ -f "$dir/docs/GITHUB_MANUAL.md" ]; then
        printf '%s\n' "$dir/docs/GITHUB_MANUAL.md"
        return 0
    fi
    for dir in "$HOME/.config/powershell7-dev-kit/docs" "$HOME/.config/yazi/docs"; do
        if [ -f "$dir/GITHUB_MANUAL.md" ]; then
            printf '%s\n' "$dir/GITHUB_MANUAL.md"
            return 0
        fi
    done
    return 1
}

# ghhelp            read the manual with Glow (markdown), falling back to the pager
# ghhelp nvim       open it in Neovim; ghhelp pdf/docx/html  open the exported copy
ghhelp() {
    local manual opener
    manual="$(ghmanual_path)" || {
        echo '未找到 GITHUB_MANUAL.md（未部署且不在仓库内）。在线版: https://docs.github.com' >&2
        return 1
    }
    case "${1:-}" in
        nvim|vi|edit) nvim -- "$manual"; return ;;
        pdf|docx|html)
            opener="$(ghmanual_export "$(dirname "$manual")/export/GITHUB_MANUAL.$1" "$1")" || return 1
            if command -v xdg-open >/dev/null 2>&1; then
                xdg-open "$opener" >/dev/null 2>&1 &
            elif [ "$(uname)" = "Darwin" ]; then
                open "$opener" >/dev/null 2>&1 &
            else
                explorer.exe "$(cygpath -w "$opener")" >/dev/null 2>&1 || true
            fi
            return ;;
        help|-h) devhelp; return ;;
    esac
    if command -v glow >/dev/null 2>&1; then
        glow -p "$manual"
    elif command -v nvim >/dev/null 2>&1; then
        nvim -- "$manual"
    elif command -v less >/dev/null 2>&1; then
        less "$manual"
    else
        cat "$manual"
    fi
}
# Exported formats live next to the manual (docs/export) or beside it after deploy.
ghmanual_export() {
    local file="$1" kind="$2"
    if [ -f "$file" ]; then
        printf '%s\n' "$file"
        return 0
    fi
    if devkit_zh; then
        echo "尚未生成 $kind 版本：在仓库内运行 scripts/Build-Manuals.ps1" >&2
    else
        echo "$kind export not generated yet: run scripts/Build-Manuals.ps1 in the repo" >&2
    fi
    return 1
}
