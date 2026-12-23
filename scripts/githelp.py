"""Interactive Git/GitHub assistant tailored for beginners and team collaboration.

Only runs commands initiated or confirmed by the user. Never executes shell pipelines
or silently modifies the repository or remote.
"""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unicodedata

ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
COLOR_SUBCOMMANDS = {"diff", "show", "log", "status", "branch", "grep", "blame", "stash"}
NO_COLOR_FLAGS = {"--porcelain", "-z", "--no-color"}


def _enable_windows_vt():
    if os.name != "nt" or not sys.stdout.isatty():
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


def _use_color():
    return (
        not os.environ.get("NO_COLOR")
        and os.environ.get("TERM") != "dumb"
        and bool(getattr(sys.stdout, "isatty", lambda: False)())
    )


def strip_ansi(text):
    return ANSI_RE.sub("", text)


def _c(text, code):
    return f"\033[{code}m{text}\033[0m" if _use_color() else text


def _bold(text):
    return _c(text, "1")


def _dim(text):
    return _c(text, "2")


def _cyan(text):
    return _c(text, "36")


def _cyan_b(text):
    return _c(text, "1;36")


def _green(text):
    return _c(text, "32")


def _yellow(text):
    return _c(text, "33")


def _yellow_b(text):
    return _c(text, "1;33")


def _blue(text):
    return _c(text, "34")


def _red_b(text):
    return _c(text, "1;31")


def _magenta(text):
    return _c(text, "35")


def display_width(text):
    plain = strip_ansi(text)
    total = 0
    for ch in plain:
        if unicodedata.combining(ch):
            continue
        total += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return total


def clip_text(text, max_width):
    if max_width <= 1:
        return text[:max_width]
    if display_width(text) <= max_width:
        return text
    out = []
    width = 0
    for ch in text:
        cw = 0 if unicodedata.combining(ch) else (2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1)
        if width + cw > max_width - 1:
            break
        out.append(ch)
        width += cw
    return "".join(out) + "…"


def _card_width():
    cols = shutil.get_terminal_size((74, 24)).columns
    return max(58, min(cols - 2, 82))


def _box_top(title, width):
    title_w = display_width(title)
    fill = max(2, width - 5 - title_w)
    return _dim("╭─ ") + title + _dim(" " + "─" * fill + "╮")


def _box_row(content, width):
    inner = width - 4
    pad = max(0, inner - display_width(content))
    return _dim("│ ") + content + " " * pad + _dim(" │")


def _box_bottom(width):
    return _dim("╰" + "─" * (width - 2) + "╯")


def _highlight_cmd(text):
    return _cyan(text)

RULES = [
    ("not a git repository|不是一个 git 仓库",
     "当前目录不是 Git 仓库。请先 cd 进入项目目录（或用 git clone 克隆仓库 / git init 新建仓库），再运行 githelp。"),
    ("user\\.name|user\\.email|please tell me who you are",
     "尚未设置 Git 身份。请先执行（替换为你的真实信息）：\n"
     '  git config --global user.name "你的名字"\n'
     '  git config --global user.email "你的邮箱"  （可用 GitHub 提供的 noreply 邮箱）'),
    ("not a git command|unknown command|unknown flag|unknown option|unrecognized option",
     "检查子命令或选项拼写。输入 git help -a 或 gh help 查看可用命令。"),
    ("command not found",
     "系统找不到这个命令。先确认是否已安装并加入 PATH：Git 需要 git；GitHub CLI 需要 gh（winget install GitHub.cli 或到 cli.github.com 下载）。"),
    ("pathspec|did not match any files",
     "先输入 git status --short，核对文件名、相对路径或分支。含空格的路径用双引号包住。"),
    ("no upstream branch|no tracking information",
     "当前分支还没有关联远端分支。先用 git branch -vv 和 git remote -v 核对；确认要发布后用 git push -u origin HEAD。"),
    ("not logged|gh auth login|gh_token|authentication required|401 unauthorized",
     "尚未登录 GitHub CLI 或登录已失效。先用 gh auth status 核对，再在普通终端执行 gh auth login --web。"),
    ("could not resolve|failed to connect|connection timed out|error connecting|network is unreachable",
     "连接远端失败。检查网络、DNS 和代理配置，用 git remote -v 核对地址，连接恢复后再试。"),
    ("ssl certificate problem|tls certificate",
     "SSL/TLS 证书校验失败，常见于公司代理或杀毒软件拦截网络。不要关闭校验：先检查代理设置，或把企业根证书加入系统信任库。"),
    ("nothing to commit|no changes added",
     "没有已暂存的改动可提交。先用 git status --short 检查：需要提交时先 git add -- 文件名（或 git add -A），再用 git diff --staged 核对。"),
    ("problem with the editor|editor.*was invalid|editor.*could not be",
     "提交时调用的编辑器出错或被关闭，提交没有完成。最简单：git commit -m \"说明\" 直接带说明提交；或先设置编辑器：git config --global core.editor \"code -w\"（VS Code）。"),
    ("index.lock",
     "可能有其他 Git 操作（或编辑器插件）正在运行。等待几秒后重试，不要直接删除锁文件。"),
    ("detached head",
     "你处于游离 HEAD（直接停留在某个历史提交上查看，不在任何分支上）。只想回去：git switch - 返回原分支。在这里做了提交想保留：git switch -c 新分支名 把提交带走。"),
    ("already exists",
     "目标名称已存在。若分支或远端重名，先用 git branch -a 或 git remote -v 查看，再换个名字或确认后操作。"),
    ("gh013|repository rule violations",
     "远端仓库规则拦截了这次推送。查看上方具体规则：若检测到密钥，先撤销密钥并从待推送提交中清除；若要求代码审查，请新建分支走 PR 流程。"),
    ("rebase.*conflict|could not apply",
     "变基（rebase）遇到冲突。先用 git status 查看冲突文件，手动修复并删除冲突标记后 git add -- <文件>，再 git rebase --continue。想放弃时先备份手改内容，再用 git rebase --abort。"),
    ("refusing to merge unrelated histories",
     "两个仓库没有共同历史（常见于本地 git init 后又关联了远端已有提交的仓库）。确认确实要合并后执行：git pull origin main --allow-unrelated-histories；更推荐新手删掉本地目录重新 git clone。"),
    ("conflict|unmerged|needs merge",
     "存在代码冲突。用 git diff --name-only --diff-filter=U 列出冲突文件，逐个编辑并清除 <<<<</=====/>>>>> 标记，git add -- <文件> 后复查 git status。合并中用 git merge --continue；变基中用 git rebase --continue。"),
    ("protected branch|gh006",
     "这是受保护的主分支，禁止直接推送或强推。请新建分支再走 PR：\n"
     "  git switch -c feat/my-fix  →  git push -u origin HEAD  →  gh pr create"),
    ("divergent branches|need to specify how to reconcile",
     "你和队友同时修改了同一条分支，历史已分叉。先用 git log --oneline --left-right \"HEAD...@{upstream}\" 对比差异，与队友确认后选择合并（git pull --no-rebase）或变基（git pull --rebase），切勿盲目强推。"),
    ("non-fast-forward|fetch first",
     "推送被拒：远端已有队友的新提交。先确认工作区干净（git status），再运行 git fetch，用 git status -sb 判断。仅落后可用 git pull --ff-only；已分叉先对比两端提交，勿强推。"),
    ("failed to push some refs",
     "推送被远端拒绝。看上方具体原因：仅落后先 git fetch 再 git pull --ff-only；已分叉先对比再合并；被仓库规则拦截按提示改走 PR。不要直接强推。"),
    ("would be overwritten|unstaged changes",
     "拉取会覆盖本地未提交的修改。可先 git stash push -u 保存现场，确认成功后再 git pull --ff-only，完成后用 git stash apply 恢复（确认无误前保留备份）。"),
    ("authentication failed|permission denied|403|permission to|repository not found",
     "认证或权限不足。先用 git remote -v 核对仓库地址；HTTPS 用 gh auth status 检查账号（失效时 gh auth login --web）；SSH 用 ssh -T git@github.com 核对账号。账号无误时确认你已被加入仓库协作者。"),
    ("checks failed|workflow failed|process completed with exit code",
     "CI 检查失败。用 gh run list 找到失败的运行编号，再运行 gh run view <编号> --log-failed。优先修第一条失败原因，仅在临时网络/服务故障时重试。"),
    ("lf will be replaced by crlf|crlf will be replaced by lf",
     "这只是换行符自动转换的提示（Windows CRLF 与 Linux LF 的差异），一般无害，改动照常生效。团队想统一规范可用 .gitattributes（推荐）或 git config core.autocrlf。"),
]

MAIN_BRANCHES = {"main", "master"}
WATCHED_SUBCOMMANDS = {
    "status", "diff", "add", "commit", "push", "pull", "fetch", "restore",
    "reset", "switch", "checkout", "merge", "rebase", "stash", "log", "init",
}
SKIP_NEXT_STEPS_FLAGS = {"--no-index", "--help", "-h", "--version"}
IN_PROGRESS_MARKERS = (
    ("rebase-merge", "rebase"),
    ("rebase-apply", "rebase"),
    ("MERGE_HEAD", "merge"),
    ("CHERRY_PICK_HEAD", "cherry-pick"),
    ("REVERT_HEAD", "revert"),
)


def which_tool(name):
    return shutil.which(name + ".exe" if os.name == "nt" else name)


def advice(text, tool, code):
    clean = strip_ansi(text)
    for pattern, tip in RULES:
        if re.search(pattern, clean, re.I):
            return tip
    if tool == "gh":
        if code == 4:
            return "需要登录。请在普通终端运行 gh auth login --web。"
        return "检查上方报错。先用 gh auth status 确认账号，再用 gh repo view 检查目标仓库和访问权限。"
    return "先看上方第一条报错，用 git status 检查当前操作，再用 git help -a 核对子命令。"


def format_cmd(args):
    parts = []
    for arg in args:
        if not arg or any(c.isspace() or c in '"\\$`' for c in arg):
            escaped = arg.replace('"', '\\"')
            parts.append(f'"{escaped}"')
        else:
            parts.append(arg)
    return " ".join(parts)


def format_git_path(path, prefix):
    if not path.isprintable() or '"' in path or "\ufffd" in path:
        return None
    name = path[len(prefix):] if prefix and path.startswith(prefix) else (":/" + path if prefix else path)
    if any(c in path for c in "*?[:"):
        name = ":(top,literal)" + path
    return name


def _git_read(exe, *options, cwd=None):
    kwargs = {"env": _lab_env()} if cwd is not None and (Path(cwd).parent / ".githelp-lab").is_file() else {}
    return subprocess.run(
        [exe, "--no-optional-locks", *options],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=8,
        check=True,
        **kwargs,
    ).stdout


def inspect_repo(exe, cwd=None):
    """Read local repository state only. Never modifies the repo or hits the network."""
    try:
        records = _git_read(exe, "status", "--porcelain=v2", "-z", "--branch", "--untracked-files=all", cwd=cwd)
        root = os.fsdecode(_git_read(exe, "rev-parse", "--show-toplevel", cwd=cwd).rstrip(b"\n"))
        prefix = _git_read(exe, "rev-parse", "--show-prefix", cwd=cwd).decode("utf8", "replace").rstrip("\n")
        gitdir = os.fsdecode(_git_read(exe, "rev-parse", "--absolute-git-dir", cwd=cwd).rstrip(b"\n"))
    except (subprocess.SubprocessError, OSError, UnicodeError):
        return None

    headers = {}
    conflicts, staged, modified, untracked, pending = [], [], [], [], []
    seen_pending = set()
    rows = iter(records.decode("utf8", "replace").split("\0"))
    for row in rows:
        if row.startswith("# branch."):
            key, _, value = row[9:].partition(" ")
            headers[key] = value
        elif row.startswith("u "):
            conflicts.append(row.split(" ", 10)[-1])
        elif row.startswith("? "):
            path = row[2:]
            untracked.append(path)
            if path not in seen_pending:
                pending.append(path)
                seen_pending.add(path)
        elif row.startswith(("1 ", "2 ")):
            is_rename = row.startswith("2 ")
            if is_rename:
                next(rows, None)  # original path of a rename
            path = row.split(" ", 9 if is_rename else 8)[-1]
            if row[2] != ".":
                staged.append(path)
            if row[3] != ".":
                modified.append(path)
                if path not in seen_pending:
                    pending.append(path)
                    seen_pending.add(path)

    in_progress = None
    for marker, action in IN_PROGRESS_MARKERS:
        if os.path.exists(os.path.join(gitdir, marker)):
            in_progress = action
            break

    try:
        remotes = [r.decode("utf8", "replace") for r in _git_read(exe, "remote", cwd=cwd).splitlines() if r]
    except (OSError, subprocess.SubprocessError):
        remotes = []

    default_branch = "main"
    try:
        ref = _git_read(exe, "symbolic-ref", "--short", "refs/remotes/origin/HEAD", cwd=cwd).decode("utf8", "replace").strip()
        if ref.startswith("origin/"):
            default_branch = ref[7:]
    except (OSError, subprocess.SubprocessError):
        pass

    branch = headers.get("head")
    upstream = headers.get("upstream")
    counts = headers.get("ab", "").split()
    has_ab = len(counts) == 2 and counts[0].startswith("+") and counts[1].startswith("-")
    ahead = int(counts[0][1:]) if has_ab else 0
    behind = int(counts[1][1:]) if has_ab else 0

    return {
        "root": root,
        "name": os.path.basename(root.rstrip("/\\")) or root,
        "prefix": prefix,
        "gitdir": gitdir,
        "branch": branch,
        "oid": headers.get("oid"),
        "upstream": upstream,
        "has_ab": has_ab,
        "ahead": ahead,
        "behind": behind,
        "remotes": remotes,
        "in_progress": in_progress,
        "conflicts": conflicts,
        "staged": staged,
        "modified": modified,
        "untracked": untracked,
        "pending": pending,
        "default_branch": default_branch,
        "is_main": bool(branch and (branch in MAIN_BRANCHES or branch == default_branch)),
    }


def _targets_main_branch(args, state):
    pos = [a for a in args[2:] if not a.startswith("-")]
    if len(pos) <= 1:
        # `git push -f` or `git push -f origin` pushes the current branch.
        return bool(state and state.get("is_main"))
    for ref in pos[1:]:
        target = ref.lstrip("+").split(":")[-1]
        if target in MAIN_BRANCHES or (state and target == state.get("default_branch")):
            return True
        if target == "HEAD" and state and state.get("is_main"):
            return True
    return False


def _gh_danger_reason(args):
    """Confirm destructive GitHub CLI actions; repo deletion requires the FORCE token."""
    if len(args) < 3 or args[2] != "delete":
        return None
    sub = args[1]
    if sub == "repo":
        return (
            "critical",
            "gh repo delete 会永久删除整个远端仓库（包括全部代码、PR、Issue、Release），无法恢复。",
            "FORCE",
            "只是想删掉本地克隆：直接删除本地文件夹即可。想保留仓库但停止使用：在 GitHub 网页 Settings 里 Archive。",
        )
    return (
        "high",
        f"gh {sub} delete 会删除远端的 {sub} 对象，部分类型删除后无法恢复。",
        "y",
        "确认名称/编号无误再执行；删除 Release/PR 前先在网页上核对内容。",
    )


def danger_reason(args, state=None):
    """Return (level, message, required_token, safer_tip) if args is destructive."""
    if len(args) < 2:
        return None
    if args[0] == "gh":
        return _gh_danger_reason(args)
    if args[0] != "git":
        return None
    sub = args[1]
    rest = args[2:]

    if sub == "push":
        has_force = any(
            a == "--force" or a == "-f" or (a.startswith("-") and not a.startswith("--") and "f" in a[1:])
            for a in rest
        )
        has_lease = any(a == "--force-with-lease" or a.startswith("--force-with-lease=") for a in rest)
        has_plus_ref = any(not a.startswith("-") and a.startswith("+") for a in rest)
        if has_force or has_plus_ref:
            if _targets_main_branch(args, state):
                return (
                    "critical",
                    "你正在强制推送到主分支（可能直接覆盖队友已经提交的历史，造成团队代码丢失）。",
                    "FORCE",
                    "建议取消，改用新分支 + Pull Request 提交改动。",
                )
            return (
                "high",
                "强制推送会改写远端分支历史；如果队友也基于旧历史提交过，会导致协作冲突。",
                "y",
                "确认只有你自己在使用此分支时，建议优先使用 git push --force-with-lease。",
            )
        if has_lease and _targets_main_branch(args, state):
            return (
                "critical",
                "你正在用 --force-with-lease 改写主分支历史，多人协作中主分支通常禁止强推。",
                "FORCE",
                "建议取消，改用新分支 + Pull Request 提交改动。",
            )
        if any(a == "--delete" or a == "-d" for a in rest) or any(
            not a.startswith("-") and len(a) > 1 and a.startswith(":") for a in rest
        ):
            return (
                "high",
                "这条命令会删除远端分支。若队友还在该分支上工作，之后无法直接同步。",
                "y",
                "删除前与队友确认；清理自己已合并的分支前可先用 git branch -d 确认已合并。",
            )

    if sub == "reset" and "--hard" in rest:
        return (
            "high",
            "git reset --hard 会永久丢弃所有未提交的修改和暂存内容，无法通过 Git 直接恢复。",
            "y",
            "想保留改动请改用：git stash push -u 或 git reset --soft HEAD~1。",
        )

    if sub == "clean":
        is_dry_run = "-n" in rest or "--dry-run" in rest or any(
            a.startswith("-") and not a.startswith("--") and "n" in a[1:] for a in rest
        )
        has_force = "--force" in rest or any(
            a.startswith("-") and not a.startswith("--") and "f" in a[1:] for a in rest
        )
        if has_force and not is_dry_run:
            return (
                "high",
                "git clean -f 会永久删除未跟踪的新文件/目录，不会进入回收站。",
                "y",
                "建议先运行 git clean -nd 预览将被删除的文件列表。",
            )

    if sub == "restore":
        has_staged = "--staged" in rest or "-S" in rest
        has_worktree = "--worktree" in rest or "-W" in rest
        if (not has_staged) or has_worktree:
            return (
                "high",
                "这会丢弃工作区中尚未暂存的本地修改，覆盖后无法恢复。",
                "y",
                "只想取消暂存并保留修改，请用：git restore --staged -- <文件>。",
            )

    if sub == "checkout" and "--" in rest:
        return (
            "high",
            "git checkout -- 会丢弃对应文件中尚未暂存的修改，无法恢复。",
            "y",
            "想先备份修改请用：git stash push -u。",
        )

    if sub == "branch":
        has_big_d = "-D" in rest or ("--delete" in rest and "--force" in rest)
        if has_big_d:
            return (
                "high",
                "git branch -D 会强制删除分支，即使里面的提交还没合并。",
                "y",
                "若只想删除已合并分支，请改用更安全的：git branch -d <分支名>。",
            )

    return None


def _prompt_line(prompt):
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def confirm_command(args, *, danger=None, ask_confirm=False):
    if danger:
        level, msg, token, safer = danger
        if level == "critical":
            header = _red_b("[githelp · 高危操作拦截]")
        else:
            header = _yellow_b("[githelp · 危险操作提醒]")
        print(f"\n{header}")
        print(f"  {_dim('即将执行：')}{_highlight_cmd(format_cmd(args))}")
        print(f"  {_dim('风险说明：')}{msg}")
        print(f"  {_dim('更安全做法：')}{_green(safer)}")
        if token == "y":
            answer = _prompt_line(_yellow("确定仍要执行吗？输入 y 确认，直接回车取消 [y/N]："))
            return bool(answer and answer.strip().lower() in ("y", "yes"))
        answer = _prompt_line(_red_b(f"确定仍要执行吗？请输入 {token} 确认，直接回车取消："))
        return bool(answer and answer.strip() == token)
    if ask_confirm:
        print(f"\n  {_dim('即将执行：')}{_highlight_cmd(format_cmd(args))}")
        answer = _prompt_line(_cyan("  确认执行？输入 y 确认，直接回车取消 [y/N]："))
        return bool(answer and answer.strip().lower() in ("y", "yes"))
    return True


def _is_interactive_cmd(args):
    return (
        args[1:3] in (["auth", "login"], ["auth", "refresh"])
        or "-i" in args
        or "--interactive" in args
        or args[1:3] in (["pr", "create"], ["issue", "create"])
        or (args[1:2] == ["commit"] and "-m" not in args)
    )


RUN_TIMEOUT_SECONDS = 1800


def _kill_process(proc):
    """Best-effort termination including child processes on Windows."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    else:
        try:
            proc.kill()
        except OSError:
            pass


def run_args(args, exe, *, ask_confirm=False, confirm_danger=True, show_next=True, cwd=None, env=None):
    """Execute a pre-tokenized git/gh command safely without a shell."""
    tool = args[0]
    state = inspect_repo(exe, cwd=cwd) if (tool == "git" and confirm_danger) else None
    danger = danger_reason(args, state) if confirm_danger else None
    if not confirm_command(args, danger=danger, ask_confirm=ask_confirm):
        print("已取消，未做任何修改。")
        return False

    interactive = _is_interactive_cmd(args)
    popen_cmd = [exe, *args[1:]]
    if (
        tool == "git"
        and not interactive
        and _use_color()
        and len(args) > 1
        and args[1] in COLOR_SUBCOMMANDS
        and not any(flag in args for flag in NO_COLOR_FLAGS)
        and not any(a.startswith("color.ui=") for a in args)
    ):
        popen_cmd = [exe, "-c", "color.ui=always", *args[1:]]
    tail = bytearray()
    timed_out = threading.Event()
    with subprocess.Popen(
        popen_cmd,
        cwd=cwd,
        stdout=None if interactive else subprocess.PIPE,
        stderr=None if interactive else subprocess.STDOUT,
        **({"env": env} if env is not None else {}),
    ) as proc:
        watchdog = threading.Timer(RUN_TIMEOUT_SECONDS, lambda: (timed_out.set(), _kill_process(proc)))
        watchdog.daemon = True
        try:
            watchdog.start()
            try:
                if proc.stdout:
                    while True:
                        chunk = proc.stdout.read1(8192)
                        if not chunk:
                            break
                        if hasattr(sys.stdout, "buffer"):
                            sys.stdout.buffer.write(chunk)
                            sys.stdout.buffer.flush()
                        else:
                            sys.stdout.write(chunk.decode("utf8", "replace"))
                            sys.stdout.flush()
                        tail.extend(chunk)
                        del tail[:-32768]
                code = proc.wait()
            except KeyboardInterrupt:
                proc.terminate()
                raise
        finally:
            watchdog.cancel()

    if timed_out.is_set():
        print(f"\n{_yellow_b('[githelp · 超时]')} 命令超过 {RUN_TIMEOUT_SECONDS // 60} 分钟未结束，已自动终止。")
        return False

    if code and not (
        code == 1 and args[1:2] == ["diff"] and ("--exit-code" in args or "--quiet" in args)
    ):
        print(f"\n{_red_b(f'[githelp · {code}]')} {advice(tail.decode('utf8', 'replace'), tool, code)}")
        return False

    if (
        show_next
        and tool == "git"
        and len(args) > 1
        and args[1] in WATCHED_SUBCOMMANDS
        and not any(flag in args for flag in SKIP_NEXT_STEPS_FLAGS)
    ):
        next_steps(exe, args, cwd=cwd)
    return True


def run_line(line, *, ask_confirm=False, confirm_danger=True, show_next=True, cwd=None):
    lexer = shlex.shlex(line, posix=True, punctuation_chars=";&|<>")
    lexer.whitespace_split = True
    lexer.commenters = ""
    lexer.escape = ""
    args = list(lexer)
    if not args:
        return False
    if args[0] not in ("git", "gh") or any(re.fullmatch(r"[;&|<>]+", a) for a in args):
        print("每次只输入一条 git 或 gh 命令，不支持管道、重定向或组合命令。")
        return False
    tool = args[0]
    exe = which_tool(tool)
    if not exe:
        print(f"找不到 {tool}，请检查安装和 PATH。")
        return False
    return run_args(args, exe, ask_confirm=ask_confirm, confirm_danger=confirm_danger, show_next=show_next, cwd=cwd)


def next_steps(exe, args, cwd=None):
    """Inspect local state only and print concise next-step hints."""
    state = inspect_repo(exe, cwd=cwd)
    if not state:
        print("无法读取工作区，请用 git status 检查所在目录。")
        return

    print(f"\n{_cyan_b('▸ 下一步')} {_dim('（可直接在菜单选编号，或自行输入）')}")
    if state["conflicts"]:
        print(f"  {_red_b('!')} {advice('unmerged', 'git', 1)}")
        return
    if state["in_progress"]:
        print(f"  {_yellow('●')} 正在进行 {_bold(state['in_progress'])}，先用 {_highlight_cmd('git status')} 核对进度，按 Git 提示继续或放弃。")
        return

    pending = state["pending"]
    staged = state["staged"]
    prefix = state["prefix"]
    if pending:
        print(f"  {_yellow('~')} 还有 {_bold(str(len(pending)))} 项未暂存或未跟踪，以下命令任选其一：")
        for path in pending[:5]:
            name = format_git_path(path, prefix)
            if name is None:
                print(f"    {_dim('特殊文件名请用 git status 检查。')}")
                continue
            add_cmd = f'git add -- "{name}"'
            print(f"    {_dim('添加单项')}  {_highlight_cmd(add_cmd)}")
        if len(pending) > 5:
            print(f"    {_dim('查看其余')}  {_highlight_cmd('git status --short')}")
        print(f"    {_dim('添加全部')}  {_highlight_cmd('git add -A')} {_dim('（含删除和新文件，请先检查）')}")
    if staged:
        print(f"  {_green('+')} 已暂存 {_bold(str(len(staged)))} 项。提交只包含暂存区内容。")
        if not (args[1] == "diff" and ("--staged" in args or "--cached" in args)):
            print(f"    {_dim('核对差异')}  {_highlight_cmd('git diff --staged')}")
        commit_cmd = 'git commit -m "填写本次改动说明"'
        print(f"    {_dim('确认提交')}  {_highlight_cmd(commit_cmd)}")
    if (pending or staged) and state["is_main"]:
        print(f"  {_yellow('提示：')}当前在主分支 {_bold(state['branch'])}，多人协作建议先新建分支：{_highlight_cmd('git switch -c feat/任务名')}")
    if pending or staged:
        if args[1] != "commit":
            return

    branch = state["branch"]
    if not branch or branch == "(detached)":
        print(f"  {_yellow('!')} 当前没有检出分支。先用 {_highlight_cmd('git branch')} 查看分支，确认后创建或切换分支。")
        return
    if state["oid"] == "(initial)":
        print(f"  {_dim('●')} 尚无提交。先创建文件，再输入 {_highlight_cmd('git status')}。")
        return
    if not state["upstream"]:
        print(f"  {_blue('●')} 暂无跟踪分支。核对远端  {_highlight_cmd('git remote -v')}")
        if "origin" in state["remotes"]:
            print(f"    {_dim('首次发布')}  {_highlight_cmd('git push -u origin HEAD')}")
        return
    if not state["has_ab"]:
        print(f"  {_yellow('●')} 无法判断上游进度。先用 {_highlight_cmd('git branch -vv')} 检查跟踪关系。")
    elif state["behind"] > 0:
        if state["ahead"] > 0:
            compare_cmd = 'git log --oneline --left-right "HEAD...@{upstream}"'
            print(f"  {_red_b('●')} 分支已分叉，先比较两端提交  {_highlight_cmd(compare_cmd)}")
        elif pending or staged:
            print(f"  {_yellow('●')} 上游领先。先处理剩余改动，再检查 {_highlight_cmd('git status')}。")
        else:
            print(f"  {_yellow('●')} 上游领先，确认后快进更新  {_highlight_cmd('git pull --ff-only')}")
    elif state["ahead"] > 0:
        print(f"  {_green('↑')} 按本地记录有 {_bold(str(state['ahead']))} 个提交待推送（未提交的修改不会推送）。")
        log_cmd = 'git log --oneline "@{upstream}..HEAD"'
        print(f"    {_dim('核对提交')}  {_highlight_cmd(log_cmd)}")
        print(f"    {_dim('确认推送')}  {_highlight_cmd('git push')}")
    else:
        print(f"  {_green('✓')} 按本地记录，当前分支与上游一致。无需推送。")
        if not state["is_main"] and which_tool("gh"):
            print(f"    {_dim('多人协作')}  如需请队友审查，可发起 PR  {_highlight_cmd('gh pr create')}")


def _sync_summary(state):
    branch = state["branch"]
    if not branch or branch == "(detached)":
        return "分离头指针（不在任何分支上），建议先新建分支保存工作"
    if state["oid"] == "(initial)":
        return "新建仓库（尚无提交）"
    if not state["upstream"]:
        return "尚未关联远端分支（本地分支还没推送）"
    if not state["has_ab"]:
        return f"跟踪 {state['upstream']}（暂无法判断领先/落后）"
    ahead, behind = state["ahead"], state["behind"]
    if ahead > 0 and behind > 0:
        return f"与 {state['upstream']} 已分叉（本地多 {ahead} 个 / 远端多 {behind} 个）"
    if behind > 0:
        return f"落后 {state['upstream']} {behind} 个提交（建议先拉取队友更新）"
    if ahead > 0:
        return f"领先 {state['upstream']} {ahead} 个提交（待推送到远端）"
    return f"与 {state['upstream']} 一致（本地快照，不确定远端更新可先 fetch）"


def _sync_dot(state):
    branch = state["branch"]
    if not branch or branch == "(detached)" or not state["has_ab"]:
        return _yellow("●")
    if state["oid"] == "(initial)" or not state["upstream"]:
        return _blue("●")
    if state["ahead"] > 0 and state["behind"] > 0:
        return _red_b("●")
    if state["behind"] > 0 or state["ahead"] > 0:
        return _yellow("●")
    return _green("●")


def print_status(state, show_files=True):
    width = _card_width()
    inner = width - 4
    if not state:
        print()
        print(_box_top(_cyan_b("githelp") + _dim(" · ") + _yellow("未检测到仓库"), width))
        print(_box_row("当前目录不是 Git 仓库", width))
        print(_box_row(f"{_dim('已有项目：')}cd 到项目目录，或 {_highlight_cmd('git clone <地址>')}", width))
        print(_box_row(f"{_dim('从零开始：')}确认目录后执行 {_highlight_cmd('git init')}", width))
        print(_box_bottom(width))
        return

    branch = state["branch"] or "(未知)"
    if branch == "(detached)":
        branch_label = _yellow("分离头指针 (detached HEAD)")
    elif state["is_main"]:
        branch_label = f"{_bold(branch)}  {_yellow('[主分支 · 建议开新分支]')}"
    else:
        branch_label = _cyan_b(branch)

    title = _cyan_b("githelp") + _dim(" · ") + _bold(clip_text(state["name"], max(12, inner - 14)))
    print()
    print(_box_top(title, width))
    print(_box_row(f"{_dim('分支')}  {branch_label}", width))
    if state["in_progress"]:
        print(_box_row(f"{_dim('进行')}  {_red_b('正在进行 ' + state['in_progress'])}（请先完成或放弃）", width))
    sync_text = clip_text(_sync_summary(state), max(20, inner - 8))
    print(_box_row(f"{_dim('同步')}  {_sync_dot(state)} {sync_text}", width))

    counts = []
    if state["conflicts"]:
        counts.append(_red_b(f"冲突 {len(state['conflicts'])}"))
    if state["staged"]:
        counts.append(_green(f"已暂存待提交 {len(state['staged'])} 个"))
    if state["modified"]:
        counts.append(_yellow(f"已修改未暂存 {len(state['modified'])} 个"))
    if state["untracked"]:
        counts.append(_magenta(f"新文件未跟踪 {len(state['untracked'])} 个"))
    summary = _dim(" · ").join(counts) if counts else _green("干净（没有未保存改动）")
    print(_box_row(f"{_dim('文件')}  {summary}", width))

    if show_files and (state["conflicts"] or state["staged"] or state["modified"] or state["untracked"]):
        items = []
        for p in state["conflicts"]:
            items.append(("!", "冲突", _red_b, p))
        for p in state["staged"]:
            items.append(("+", "已暂存", _green, p))
        for p in state["modified"]:
            items.append(("~", "已修改", _yellow, p))
        for p in state["untracked"]:
            items.append(("?", "新文件", _magenta, p))
        path_budget = max(16, inner - 18)
        for glyph, label, color_fn, path in items[:6]:
            tag = f"[{label}]"
            short_path = clip_text(path, path_budget)
            left_w = 6 + 2 + display_width(short_path)
            gap = max(2, inner - left_w - display_width(tag))
            row = f"      {color_fn(glyph)} {short_path}{' ' * gap}{color_fn(tag)}"
            print(_box_row(row, width))
        if len(items) > 6:
            print(_box_row(f"      {_dim(f'… 还有 {len(items) - 6} 项（可输入 git status 查看全部）')}", width))
    print(_box_bottom(width))


def _collab_step_index(state):
    if not state:
        return 0
    if state["conflicts"] or state["in_progress"]:
        return 0
    if state["behind"] > 0 and not state["pending"] and not state["staged"]:
        return 1
    if state["is_main"] and not state["pending"] and not state["staged"] and state["ahead"] == 0:
        return 2
    if state["pending"] or state["staged"]:
        return 3
    if not state["upstream"] or state["ahead"] > 0:
        return 4
    if not state["is_main"]:
        return 5
    return 1


def print_collab_guide(state):
    current = _collab_step_index(state)
    steps = [
        (1, "开工前同步远端", "git fetch → 若仅落后则 git pull --ff-only"),
        (2, "新建任务分支（别直接改主分支）", "git switch -c feat/任务名  或  fix/问题描述"),
        (3, "核对并保存本地改动", 'git diff → git add → git commit -m "说明"'),
        (4, "推送到远端分支", "首次 git push -u origin HEAD / 后续 git push"),
        (5, "发起 PR 请队友审查并合并", "gh pr create（等检查和队友审查通过再合并）"),
    ]
    width = _card_width()
    print()
    print(_box_top(_cyan_b("多人协作标准流程") + _dim(" · 分支 + PR"), width))
    for idx, title, cmd in steps:
        if idx == current:
            num = _green(f"▸ {idx}.")
            mark = "  " + _green("← 你当前大概率在这里")
            title_s = _bold(title)
        else:
            num = _dim(f"  {idx}.")
            mark = ""
            title_s = title
        print(_box_row(f"{num} {title_s}{mark}", width))
        print(_box_row(f"     {_highlight_cmd(clip_text(cmd, width - 9))}", width))
    print(_box_bottom(width))
    if state and state["is_main"] and (state["pending"] or state["staged"]):
        print(_yellow("  提醒：你目前在主分支上有未提交改动，新建分支会带上这些改动，不影响主分支。"))
    print(_dim("  提示：不要在主分支用 git push --force；遇到冲突或分叉，先看提示再动手。"))


def build_actions(state, has_gh):
    """Build context-aware numbered actions for the current repository state."""
    actions = []
    if not state:
        actions.append({"label": "初始化新仓库（当前目录）", "kind": "confirm", "tool": "git", "args": ["git", "init"]})
        actions.append({"label": "克隆已有仓库（输入地址）", "kind": "clone"})
        actions.append({"label": "检查 GitHub 登录状态", "kind": "readonly", "tool": "gh", "args": ["gh", "auth", "status"]})
        return actions

    if state["conflicts"]:
        actions.append({
            "label": "列出所有冲突文件",
            "kind": "readonly",
            "tool": "git",
            "args": ["git", "diff", "--name-only", "--diff-filter=U"],
        })
        actions.append({"label": "查看如何解决冲突（分步指引）", "kind": "conflict_help"})
        actions.append({"label": "标为已解决并暂存文件（按编号选）", "kind": "stage_pick", "files": state["conflicts"]})
        if state["in_progress"] == "rebase":
            actions.append({"label": "放弃本次变基（rebase --abort）", "kind": "confirm", "tool": "git", "args": ["git", "rebase", "--abort"]})
        elif state["in_progress"] == "merge":
            actions.append({"label": "放弃本次合并（merge --abort）", "kind": "confirm", "tool": "git", "args": ["git", "merge", "--abort"]})
        return actions

    if state["in_progress"]:
        op = state["in_progress"]
        actions.append({"label": f"查看当前 {op} 状态", "kind": "readonly", "tool": "git", "args": ["git", "status"]})
        actions.append({"label": "核对暂存差异（git diff --staged）", "kind": "readonly", "tool": "git", "args": ["git", "diff", "--staged"]})
        actions.append({"label": f"继续 {op}（{op} --continue）", "kind": "confirm", "tool": "git", "args": ["git", op, "--continue"]})
        actions.append({"label": f"放弃 {op}（{op} --abort）", "kind": "confirm", "tool": "git", "args": ["git", op, "--abort"]})
        return actions

    has_dirty = bool(state["pending"] or state["staged"])
    if state["is_main"] and has_dirty:
        actions.append({"label": "新建任务分支（推荐：把改动带到新分支，保护主分支）", "kind": "new_branch"})

    if state["modified"]:
        actions.append({"label": "查看未暂存的具体改动（git diff）", "kind": "readonly", "tool": "git", "args": ["git", "diff"]})
    if state["pending"]:
        actions.append({"label": "选择要暂存的文件（按编号选）", "kind": "stage_pick", "files": state["pending"]})
        actions.append({"label": "暂存全部改动（含新文件和删除，git add -A）", "kind": "confirm", "tool": "git", "args": ["git", "add", "-A"]})
    if state["staged"]:
        actions.append({"label": "核对已暂存的改动（git diff --staged）", "kind": "readonly", "tool": "git", "args": ["git", "diff", "--staged"]})
        actions.append({"label": "填写说明并提交（git commit -m）", "kind": "commit"})
        actions.append({"label": "取消暂存某个文件（保留修改）", "kind": "unstage_pick", "files": state["staged"]})

    branch = state["branch"]
    if not branch or branch == "(detached)":
        actions.append({"label": "新建分支以保存当前进度", "kind": "new_branch"})
        return actions

    if not has_dirty and state["oid"] != "(initial)":
        if not state["upstream"]:
            if "origin" in state["remotes"]:
                actions.append({"label": "首次推送当前分支到 origin", "kind": "confirm", "tool": "git", "args": ["git", "push", "-u", "origin", "HEAD"]})
            else:
                actions.append({"label": "查看远端地址（git remote -v）", "kind": "readonly", "tool": "git", "args": ["git", "remote", "-v"]})
        elif state["behind"] > 0 and state["ahead"] > 0:
            actions.append({
                "label": "对比本地和远端的分叉提交",
                "kind": "readonly",
                "tool": "git",
                "args": ["git", "log", "--oneline", "--left-right", "HEAD...@{upstream}"],
            })
            actions.append({"label": "合并远端改动（git pull --no-rebase）", "kind": "confirm", "tool": "git", "args": ["git", "pull", "--no-rebase"]})
        elif state["behind"] > 0:
            actions.append({"label": f"安全拉取远端 {state['behind']} 个新提交（pull --ff-only）", "kind": "confirm", "tool": "git", "args": ["git", "pull", "--ff-only"]})
        elif state["ahead"] > 0:
            actions.append({"label": f"核对待推送的 {state['ahead']} 个提交", "kind": "readonly", "tool": "git", "args": ["git", "log", "--oneline", "@{upstream}..HEAD"]})
            actions.append({"label": "推送当前分支到远端（git push）", "kind": "confirm", "tool": "git", "args": ["git", "push"]})
        else:
            actions.append({"label": "检查远端有没有队友的新提交（git fetch）", "kind": "readonly", "tool": "git", "args": ["git", "fetch"]})
            if state["is_main"]:
                actions.append({"label": "新建任务分支（开始新功能或修复）", "kind": "new_branch"})
            elif has_gh:
                actions.append({"label": "发起 Pull Request 请队友审查（gh pr create）", "kind": "pr_create"})

    if not has_dirty:
        actions.append({"label": "查看最近 10 条提交记录", "kind": "readonly", "tool": "git", "args": ["git", "log", "--oneline", "--decorate", "-n", "10"]})
    return actions


def _parse_selection(text, total):
    """Parse tokens like `1 3 5-8` into a de-duplicated ascending list of 1-based indices."""
    chosen = []
    for tok in text.split():
        if not re.fullmatch(r"\d+(?:-\d+)?", tok):
            print(f"无效编号：{tok}")
            return None
        if "-" in tok:
            lo, hi = (int(part) for part in tok.split("-"))
            if lo > hi:
                lo, hi = hi, lo
        else:
            lo = hi = int(tok)
        if lo < 1 or hi > total:
            print(f"编号超出范围：{tok}")
            return None
        chosen.extend(range(lo, hi + 1))
    if not chosen:
        return None
    return sorted(dict.fromkeys(chosen))


def _pick_files(files, prefix, prompt_title):
    per_page = 20
    pages = max(1, (len(files) + per_page - 1) // per_page)
    page = 0
    while True:
        start = page * per_page
        title = prompt_title if pages == 1 else f"{prompt_title}（第 {page + 1}/{pages} 页）"
        print(f"\n{title}")
        for i, path in enumerate(files[start:start + per_page], start + 1):
            print(f"  {i}. {path}")
        if pages > 1:
            print(_dim(f"  共 {len(files)} 个 · n 下一页 · p 上一页"))
        raw = _prompt_line("输入编号（可混合范围如 1 3 5-8），a 全选，回车取消：")
        if raw is None or not raw.strip():
            return None
        val = raw.strip().lower()
        if pages > 1 and val in ("n", "p"):
            if val == "n" and page + 1 < pages:
                page += 1
            elif val == "p" and page > 0:
                page -= 1
            continue
        if val == "a":
            indices = list(range(1, len(files) + 1))
        else:
            indices = _parse_selection(val, len(files))
            if indices is None:
                continue
        formatted = []
        for idx in indices:
            path = files[idx - 1]
            safe = format_git_path(path, prefix)
            if safe is None:
                print(f"特殊文件名暂不支持自动选择，请自行检查：{path!r}")
                return None
            formatted.append(safe)
        return formatted


def _execute_action(action, git_exe, state):
    kind = action["kind"]
    if kind == "readonly":
        exe = git_exe if action["tool"] == "git" else which_tool(action["tool"])
        if not exe:
            print(f"找不到 {action['tool']}，请检查安装和 PATH。")
            return
        run_args(action["args"], exe, ask_confirm=False, show_next=False)
        return

    if kind == "confirm":
        exe = git_exe if action["tool"] == "git" else which_tool(action["tool"])
        if not exe:
            print(f"找不到 {action['tool']}，请检查安装和 PATH。")
            return
        run_args(action["args"], exe, ask_confirm=True, show_next=True)
        return

    if kind == "stage_pick":
        paths = _pick_files(action["files"], state["prefix"], "请选择要暂存的文件：")
        if not paths:
            print("已取消。")
            return
        run_args(["git", "add", "--", *paths], git_exe, ask_confirm=True, show_next=True)
        return

    if kind == "unstage_pick":
        paths = _pick_files(action["files"], state["prefix"], "请选择要取消暂存的文件（会保留本地修改）：")
        if not paths:
            print("已取消。")
            return
        run_args(["git", "restore", "--staged", "--", *paths], git_exe, ask_confirm=True, show_next=True)
        return

    if kind == "commit":
        if state["is_main"]:
            print(f"\n提醒：你当前在主分支 {state['branch']} 上，多人协作通常不直接往主分支提交。")
            choice = _prompt_line("输入 b 先新建分支，输入 c 仍要提交到主分支，回车取消：")
            if not choice or not choice.strip():
                print("已取消。")
                return
            if choice.strip().lower() == "b":
                _execute_action({"kind": "new_branch"}, git_exe, state)
                return
            if choice.strip().lower() != "c":
                print("已取消。")
                return
        msg = _prompt_line("请输入本次提交说明（例如：修复登录按钮闪烁），回车取消：")
        if not msg or not msg.strip():
            print("已取消。")
            return
        run_args(["git", "commit", "-m", msg.strip()], git_exe, ask_confirm=True, show_next=True)
        return

    if kind == "new_branch":
        print("\n建议分支命名：feat/功能名、fix/问题名、docs/文档说明（避免空格）")
        raw = _prompt_line("请输入新分支名（回车取消）：")
        if not raw or not raw.strip():
            print("已取消。")
            return
        name = raw.strip()
        if any(c.isspace() for c in name):
            print("分支名不能包含空格，请用短横线 - 连接。")
            return
        run_args(["git", "switch", "-c", name], git_exe, ask_confirm=True, show_next=True)
        return

    if kind == "clone":
        url = _prompt_line("请输入仓库地址（例如 https://github.com/OWNER/REPO.git，回车取消）：")
        if not url or not url.strip():
            print("已取消。")
            return
        run_args(["git", "clone", url.strip()], git_exe, ask_confirm=True, show_next=False)
        return

    if kind == "pr_create":
        gh_exe = which_tool("gh")
        if not gh_exe:
            print("找不到 gh（GitHub CLI），请先安装。")
            return
        run_args(["gh", "pr", "create"], gh_exe, ask_confirm=True, show_next=False)
        return

    if kind == "conflict_help":
        print("\n── 冲突解决 4 步法")
        print("  1. 用编辑器打开下面的冲突文件，搜索 <<<<<<< 找到冲突段落")
        print("  2. 保留正确代码（可能是你的、队友的，或两边合并），删除 <<<<<<< / ======= / >>>>>>> 行")
        print("  3. 回到这里选择「标为已解决并暂存文件」")
        print("  4. 所有冲突都解决后，选择继续合并 / 继续变基")
        run_args(["git", "diff", "--name-only", "--diff-filter=U"], git_exe, ask_confirm=False, show_next=False)


TROUBLESHOOT_TOPICS = [
    {
        "title": "推送被拒（non-fast-forward / fetch first）",
        "lab_id": "diverged",
        "why": "远端分支上已经有了队友的新提交，而你的本地历史还停在旧版本；直接推会覆盖队友的工作，所以 Git 拒绝了你。",
        "steps": [
            "git status   （确认本地改动已提交或先保存）",
            "git fetch   （只下载远端最新记录，不改你的文件）",
            'git log --oneline --left-right "HEAD...@{upstream}"   （看两边各有哪些提交）',
            "git pull --no-rebase   （把队友改动安全合并进来）",
            "git push   （重新推送）",
        ],
        "avoid": "不要一报错就 git push --force，那会把队友已经推送的提交覆盖掉。",
    },
    {
        "title": "合并冲突（CONFLICT / unmerged）",
        "lab_id": "conflict",
        "why": "你和队友同时改了同一个文件的同一行附近，Git 不知道该留谁的，所以暂停下来等你人工决定。",
        "steps": [
            "git diff --name-only --diff-filter=U   （列出所有冲突文件）",
            "打开冲突文件并核对标记代表的版本；普通 merge 的 HEAD 是当前分支，rebase 的 HEAD 是新基线。",
            "删掉这三行标记，留下正确的最终代码并保存",
            "git add -- <已修复的文件>   （告诉 Git 这个文件解决了）",
            "git merge --continue   （变基中则用 git rebase --continue）",
        ],
        "avoid": "不要留着 <<<<<<< / ======= / >>>>>>> 标记就直接提交；想放弃合并可用 git merge --abort。",
    },
    {
        "title": "不小心改在/提交到了 main 主分支",
        "lab_id": "branch",
        "why": "多人协作通常保护 main/master，所有人从主分支拉新分支干活，改完再发 PR 合并，避免互相踩踏。",
        "steps": [
            "还没提交时：直接 git switch -c feat/my-task   （改动会跟着你到新分支，main 保持干净）",
            "已提交但还没推送：git switch -c feat/my-task   （先把提交留在新分支，再按需回退 main）",
            "推送新分支：git push -u origin HEAD",
            "发 PR 请求审查：gh pr create",
        ],
        "avoid": "不要往受保护的主分支强推；如果不确定怎么回退 main，先让队友确认。",
    },
    {
        "title": "暂存错了文件 / 刚提交想安全撤回",
        "lab_id": "undo",
        "why": "Git 的提交分「工作区 → 暂存区 → 本地提交」三层；用温和的撤销命令只退一层，文件内容不会丢。",
        "steps": [
            "取消暂存但保留文件修改：git restore --staged -- <文件>",
            "撤回最近一次本地提交（未推送，保留所有改动）：git reset --soft HEAD~1",
            "想撤销已经推送给队友的提交：git revert HEAD   （新建一条反向提交，不改历史）",
        ],
        "avoid": "不要轻易用 git reset --hard 或 git clean -fd，它们会直接丢弃未提交内容。",
    },
    {
        "title": "本地修改阻止拉取（would be overwritten）",
        "lab_id": None,
        "why": "远端更新刚好改到了你本地还没提交的文件，Git 怕直接覆盖你的劳动成果，所以停下来保护你。",
        "steps": [
            "git status   （先看哪些文件有未提交改动）",
            "git stash push -u   （把当前修改和未跟踪新文件临时收进抽屉）",
            "git pull --ff-only   （安全拉取远端更新）",
            "git stash apply   （把刚才收起的改动放回来，确认无误再删备份）",
        ],
        "avoid": "建议用 apply 而不是直接 pop，万一恢复时冲突，抽屉里还留着一份备份。",
    },
    {
        "title": "未配置身份 / 登录或权限失败（401 / 403）",
        "lab_id": None,
        "why": "提交需要记录作者姓名邮箱；推送私有仓库则需要 GitHub 账号授权及仓库协作者权限。",
        "steps": [
            'git config --global user.name "你的名字"',
            'git config --global user.email "你的邮箱"   （可用 GitHub noreply 邮箱）',
            "gh auth status   （检查登录状态；失效则执行 gh auth login --web）",
            "git remote -v   （确认地址正确；SSH 可用 ssh -T git@github.com 自检）",
        ],
        "avoid": "绝对不要把密码、个人令牌（Token）直接粘进命令行、代码文件或报错截图里。",
    },
]


def _lab_index_by_id(level_id):
    for i, lv in enumerate(LAB_LEVELS):
        if lv["id"] == level_id:
            return i
    return None


def _print_troubleshoot_topic(topic):
    width = _card_width()
    print(_box_top(_cyan_b("故障排查") + _dim(" · ") + _bold(clip_text(topic["title"], max(14, width - 18))), width))
    print(_box_bottom(width))
    print(f"\n{_yellow_b('▸ 为什么会这样？')}")
    print(f"  {topic['why']}")
    print(f"\n{_cyan_b('▸ 安全排查步骤')}")
    for i, step in enumerate(topic["steps"], 1):
        print(f"  {_dim(f'{i}.')} {_highlight_cmd(step)}")
    print(f"\n{_red_b('▸ 切忌')}")
    print(f"  {topic['avoid']}")


def diagnose_interactive(allow_lab=True):
    width = _card_width()
    print(_box_top(_cyan_b("报错诊断 & 常见故障速查"), width))
    print(_box_row(_dim("可直接粘贴一行报错（先去掉密码/令牌），或选下方编号看详细讲解"), width))
    for i, topic in enumerate(TROUBLESHOOT_TOPICS, 1):
        tag = _green(" [可离线演练]") if (allow_lab and topic.get("lab_id")) else ""
        print(_box_row(f"  {_cyan_b(f'[{i}]')} {topic['title']}{tag}", width))
    print(_box_bottom(width))
    line = _prompt_line(f"\n{_cyan_b('›')} 输入 1–{len(TROUBLESHOOT_TOPICS)}、粘贴报错，或直接回车返回：")
    if not line or not line.strip():
        return
    raw = line.strip()
    if raw.isdigit():
        idx = int(raw) - 1
        if 0 <= idx < len(TROUBLESHOOT_TOPICS):
            topic = TROUBLESHOOT_TOPICS[idx]
            clear_screen()
            _print_troubleshoot_topic(topic)
            if allow_lab and topic.get("lab_id"):
                lab_idx = _lab_index_by_id(topic["lab_id"])
                if lab_idx is not None:
                    go = _prompt_line(f"\n{_green('按 p 立即在离线沙盒中复现并练手')}，{_dim('直接回车返回：')}")
                    if go and go.strip().lower() == "p":
                        run_lab(start_index=lab_idx)
            return
    tool = "gh" if re.search(r"\bgh\b|401 unauthorized|gh006|gh013|workflow failed", raw, re.I) else "git"
    print(f"\n{_cyan_b('[githelp · 诊断]')} {advice(raw, tool, 1)}")


def _safe_rmtree(path):
    def _force_retry(func, target, _exc):
        try:
            os.chmod(target, stat.S_IWRITE | stat.S_IREAD)
            func(target)
        except OSError:
            pass

    try:
        shutil.rmtree(path, onexc=_force_retry)
    except TypeError:
        # Python <=3.11 only has onerror (removed again in 3.14).
        def _on_error(func, target, _exc_info):
            _force_retry(func, target, _exc_info[1])

        shutil.rmtree(path, onerror=_on_error)


def _lab_progress_path():
    override = os.environ.get("GITHELP_LAB_PROGRESS")
    if override:
        return Path(override)
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "powershell7-dev-kit" / "lab-progress.json"


def _lab_progress_load():
    """Return the set of level ids previously completed (empty on any error)."""
    try:
        data = json.loads(_lab_progress_path().read_text(encoding="utf8"))
    except (OSError, ValueError):
        return set()
    if isinstance(data, dict):
        values = data.keys()
    elif isinstance(data, list):
        values = data
    else:
        return set()
    known = {lv["id"] for lv in LAB_LEVELS}
    return {key for key in values if isinstance(key, str) and key in known}


def _lab_progress_save(completed):
    path = _lab_progress_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(sorted(completed), ensure_ascii=False, indent=1), encoding="utf8")
    except OSError:
        pass


def _lab_env():
    # Do not inherit user's global aliases, hooks, credential helpers, or
    # repository/transport override variables. This is an accidental-misuse
    # prevention layer, not an OS isolation boundary against arbitrary code.
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ALLOW_PROTOCOL="file",GIT_TERMINAL_PROMPT="0",GIT_EDITOR="true",
               GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="commit.gpgSign",GIT_CONFIG_VALUE_0="false",
               LC_ALL="C")
    return env


def _lab_git(exe, cwd, *args, check=True, author=None):
    env = _lab_env()
    if author:
        name, email = author
        env["GIT_AUTHOR_NAME"] = name
        env["GIT_AUTHOR_EMAIL"] = email
        env["GIT_COMMITTER_NAME"] = name
        env["GIT_COMMITTER_EMAIL"] = email
    return subprocess.run(
        [exe, *args],
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=check,
    )


def _lab_commit_count(exe, work):
    try:
        out = _git_read(exe, "rev-list", "--count", "HEAD", cwd=work)
        return int(out.decode("ascii").strip())
    except (subprocess.SubprocessError, OSError, ValueError):
        return 0


def _lab_oid(exe, cwd, ref="HEAD"):
    try:
        return _git_read(exe, "rev-parse", ref, cwd=cwd).decode("ascii").strip()
    except (subprocess.SubprocessError, OSError, UnicodeError):
        return None


def _has_conflict_markers(path):
    try:
        text = Path(path).read_text(encoding="utf8", errors="replace")
    except OSError:
        return True
    return any(marker in text for marker in ("<<<<<<<", "=======", ">>>>>>>"))


def _lab_create_sandbox(exe, base_dir, level_id):
    base = Path(base_dir)
    (base / ".githelp-lab").touch()
    remote = base / "remote.git"
    work = base / "sandbox"
    teammate = base / "teammate"
    learner = ("Learner", "learner@example.local")
    mate = ("Teammate", "teammate@example.local")

    _lab_git(exe, base, "init", "--bare", "-b", "main", str(remote))
    _lab_git(exe, base, "init", "-b", "main", str(work))
    for k, v in (
        ("user.name", learner[0]),
        ("user.email", learner[1]),
        ("commit.gpgSign", "false"),
        ("pull.rebase", "false"),
    ):
        _lab_git(exe, work, "config", k, v)
    _lab_git(exe, work, "remote", "add", "origin", str(remote))
    (work / "README.md").write_text("# Demo Project\n\nStatus: draft\n", encoding="utf8")
    _lab_git(exe, work, "add", "README.md")
    _lab_git(exe, work, "commit", "-m", "init: create demo project", author=learner)
    _lab_git(exe, work, "push", "-u", "origin", "main")

    meta = {"initial_commits": _lab_commit_count(exe, work), "remote_tip": _lab_oid(exe, work, "HEAD")}

    if level_id == "commit":
        (work / "README.md").write_text("# Demo Project\n\nStatus: updated\n", encoding="utf8")
        (work / "notes.txt").write_text("my first practice note\n", encoding="utf8")
    elif level_id == "branch":
        (work / "app.txt").write_text("feature work in progress\n", encoding="utf8")
    elif level_id == "stash":
        (work / "experiment.txt").write_text("half-finished experiment\n", encoding="utf8")
        (work / "README.md").write_text("# Demo Project\n\nStatus: tweaking locally\n", encoding="utf8")
    elif level_id == "pull":
        _lab_git(exe, base, "clone", str(remote), str(teammate))
        (teammate / "teammate.txt").write_text("teammate added a new doc\n", encoding="utf8")
        (teammate / "README.md").write_text("# Demo Project\n\nStatus: updated by teammate\n", encoding="utf8")
        _lab_git(exe, teammate, "add", "-A")
        _lab_git(exe, teammate, "commit", "-m", "docs: add teammate notes", author=mate)
        _lab_git(exe, teammate, "push", "origin", "main")
        meta["remote_tip"] = _lab_oid(exe, teammate, "HEAD")
    elif level_id == "diverged":
        _lab_git(exe, base, "clone", str(remote), str(teammate))
        (teammate / "teammate.md").write_text("changes from teammate\n", encoding="utf8")
        _lab_git(exe, teammate, "add", "teammate.md")
        _lab_git(exe, teammate, "commit", "-m", "feat: teammate update", author=mate)
        _lab_git(exe, teammate, "push", "origin", "main")
        (work / "mine.md").write_text("changes from me\n", encoding="utf8")
        _lab_git(exe, work, "add", "mine.md")
        _lab_git(exe, work, "commit", "-m", "feat: my local update", author=learner)
        meta["remote_tip"] = _lab_oid(exe, teammate, "HEAD")
    elif level_id == "conflict":
        _lab_git(exe, base, "clone", str(remote), str(teammate))
        (teammate / "README.md").write_text("# Demo Project\n\nStatus: ready-by-teammate\n", encoding="utf8")
        _lab_git(exe, teammate, "add", "README.md")
        _lab_git(exe, teammate, "commit", "-m", "docs: teammate marks ready", author=mate)
        _lab_git(exe, teammate, "push", "origin", "main")
        (work / "README.md").write_text("# Demo Project\n\nStatus: ready-by-me\n", encoding="utf8")
        _lab_git(exe, work, "add", "README.md")
        _lab_git(exe, work, "commit", "-m", "docs: learner marks ready", author=learner)
        meta["initial_commits"] = _lab_commit_count(exe, work)
        _lab_git(exe, work, "fetch", "origin")
        _lab_git(exe, work, "merge", "origin/main", check=False)
    elif level_id == "undo":
        (work / "wrong.txt").write_text("oops debug output to keep locally\n", encoding="utf8")
        _lab_git(exe, work, "add", "wrong.txt")
        _lab_git(exe, work, "commit", "-m", "oops: committed temp debug file", author=learner)
        (work / "keep.txt").write_text("good file ready to stay staged\n", encoding="utf8")
        _lab_git(exe, work, "add", "keep.txt")


    elif level_id in {"rebase","cherry-pick","revert","reflog","bisect","tag","worktree","submodule","ignore","bare","file-url","multi-remote","bundle"}:
        def git(*args, cwd=work, check=True):
            return _lab_git(exe,cwd,*args,check=check)
        def commit(path, content, message, cwd=work):
            target=cwd/path
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_text(content,encoding="utf8")
            git("add",path,cwd=cwd)
            _lab_git(exe,cwd,"commit","-m",message,author=learner)
            return _lab_oid(exe,cwd)
        if level_id == "rebase":
            git("switch","-c","feat/rebase")
            commit("README.md","# Demo Project\n\nStatus: feature-local\n","feat: local version")
            commit("feature.txt","local feature\n","feat: local file")
            git("clone",str(remote),str(teammate),cwd=base)
            commit("README.md","# Demo Project\n\nStatus: teammate-main\n","docs: remote version",cwd=teammate)
            git("push","origin","main",cwd=teammate)
            meta["remote_tip"]=_lab_oid(exe,teammate)
        elif level_id == "cherry-pick":
            git("switch","-c","fix/source")
            meta["fix"]=commit("fix.txt","the selected fix\n","fix: selected patch")
            git("switch","main")
            meta["main_tip"]=commit("local.txt","main-specific work\n","feat: main-specific work")
        elif level_id == "revert":
            meta["bad"]=commit("bad.txt","regression\n","oops: published regression")
            git("push","origin","main")
        elif level_id == "reflog":
            git("switch","-c","feat/lost")
            meta["lost"]=commit("lost.txt","recover this\n","feat: unpublished changes")
            git("switch","main")
            git("branch","-D","feat/lost")
        elif level_id == "bisect":
            commit("demo.txt","PASS\n","test: known good")
            git("tag","good-start")
            commit("refactor.txt","still working\n","refactor: remains good")
            meta["bad"]=commit("demo.txt","FAIL\n","change: introduces regression")
            commit("after.txt","later edit\n","docs: unrelated later edit")
            git("tag","bad-end")
        elif level_id == "submodule":
            dependency=base/"dependency.git"
            git("init","--bare","-b","main",str(dependency),cwd=base)
            git("clone",str(dependency),str(teammate),cwd=base)
            meta["dependency_tip"]=commit("vision.txt","independent plugin\n","feat: plugin",cwd=teammate)
            git("push","-u","origin","main",cwd=teammate)
        elif level_id == "ignore":
            (work/"build").mkdir()
            (work/"build"/"output.bin").write_bytes(b"synthetic generated output")
            (work/"debug.log").write_text("synthetic log\n",encoding="utf8")
            (work/".gitignore").write_text("# Add build/ and *.log below\n",encoding="utf8")
        elif level_id == "file-url":
            git("remote","set-url","origin",remote.resolve().as_uri())
            meta["local_tip"]=commit("file-transfer.txt","file transport\n","feat: file protocol")
        elif level_id == "multi-remote":
            upstream=base/"upstream.git"
            git("init","--bare","-b","main",str(upstream),cwd=base)
            git("push",str(upstream),"main")
            git("clone",str(upstream),str(teammate),cwd=base)
            meta["upstream_tip"]=commit("upstream.txt","upstream changes\n","feat: upstream update",cwd=teammate)
            git("push","origin","main",cwd=teammate)

    return work, meta


def _check_lab_goal(level_id, exe, work, meta):
    state = inspect_repo(exe, cwd=work)
    if not state:
        return False
    if level_id == "commit":
        return (
            not state["pending"]
            and not state["staged"]
            and _lab_commit_count(exe, work) > meta["initial_commits"]
        )
    if level_id == "branch":
        return (
            not state["is_main"]
            and state["branch"] not in (None, "(detached)")
            and not state["pending"]
            and not state["staged"]
            and bool(state["upstream"])
            and state["ahead"] == 0
            and _lab_commit_count(exe, work) > meta["initial_commits"]
        )
    if level_id == "stash":
        try:
            stash_lines = _git_read(exe, "stash", "list", cwd=work).decode("utf8", "replace").strip()
        except (subprocess.SubprocessError, OSError, UnicodeError):
            stash_lines = ""
        return bool(stash_lines) and not state["pending"] and not state["staged"]
    if level_id == "pull":
        return (
            bool(state["upstream"])
            and state["behind"] == 0
            and _lab_oid(exe, work, "HEAD") == meta["remote_tip"]
            and (work / "teammate.txt").is_file()
        )
    if level_id == "diverged":
        return (
            not state["conflicts"]
            and not state["in_progress"]
            and state["ahead"] == 0
            and state["behind"] == 0
            and (work / "mine.md").is_file()
            and (work / "teammate.md").is_file()
        )
    if level_id == "conflict":
        return (
            not state["conflicts"]
            and not state["in_progress"]
            and not _has_conflict_markers(work / "README.md")
            and _lab_commit_count(exe, work) > meta["initial_commits"]
        )
    if level_id == "undo":
        return (
            _lab_commit_count(exe, work) == meta["initial_commits"]
            and (work / "wrong.txt").is_file()
            and ("wrong.txt" not in state["staged"])
        )
    if level_id == "rebase":
        return (state["branch"]=="feat/rebase" and not state["conflicts"] and not state["in_progress"]
                and not state["pending"] and not state["staged"] and (work/"feature.txt").is_file()
                and _lab_git(exe,work,"merge-base","--is-ancestor",meta["remote_tip"],"HEAD",check=False).returncode==0)
    if level_id == "cherry-pick":
        return (state["branch"]=="main" and not state["pending"] and not state["staged"]
                and (work/"fix.txt").is_file() and (work/"local.txt").is_file()
                and _lab_git(exe,work,"merge-base","--is-ancestor",meta["main_tip"],"HEAD",check=False).returncode==0)
    if level_id == "revert":
        return (not (work/"bad.txt").exists() and not state["pending"] and not state["staged"] and
                _lab_oid(exe,work,"HEAD")!=meta["bad"] and
                _lab_git(exe,work,"merge-base","--is-ancestor",meta["bad"],"HEAD",check=False).returncode==0 and
                _lab_oid(exe,work.parent/"remote.git","refs/heads/main")==_lab_oid(exe,work))
    if level_id == "reflog":
        return _lab_oid(exe,work,"refs/heads/recovered")==meta["lost"]
    if level_id == "bisect":
        result=_lab_git(exe,work,"bisect","log",check=False)
        return result.returncode==0 and any(("# first "+word+" commit: ["+meta["bad"]+"]") in result.stdout.decode("utf8","replace") for word in ("bad","'bad'"))
    if level_id == "tag":
        local=_lab_oid(exe,work,"refs/tags/v1.0.0")
        return bool(local and _lab_git(exe,work,"cat-file","-t","v1.0.0",check=False).stdout.strip()==b"tag"
                    and _lab_oid(exe,work.parent/"remote.git","refs/tags/v1.0.0")==local)
    if level_id == "worktree":
        sibling=work.parent/"release-worktree"
        return (state["branch"]=="main" and sibling.is_dir() and _lab_oid(exe,sibling,"HEAD")==meta["remote_tip"]
                and _lab_git(exe,sibling,"branch","--show-current",check=False).stdout.strip()==b"release/test")
    if level_id == "submodule":
        item=_lab_git(exe,work,"ls-tree","HEAD","deps/vision",check=False).stdout.decode("utf8","replace")
        return (item.startswith("160000 commit "+meta["dependency_tip"]) and
                _lab_git(exe,work,"cat-file","-e","HEAD:.gitmodules",check=False).returncode==0)
    if level_id == "ignore":
        return (not state["pending"] and not state["staged"] and _lab_commit_count(exe,work)>meta["initial_commits"]
                and _lab_git(exe,work,"check-ignore","build/output.bin",check=False).returncode==0
                and _lab_git(exe,work,"check-ignore","debug.log",check=False).returncode==0)
    if level_id == "bare":
        archive=work.parent/"archive.git"
        return (archive.is_dir() and _lab_git(exe,archive,"rev-parse","--is-bare-repository",check=False).stdout.strip()==b"true"
                and _lab_oid(exe,archive,"refs/heads/main")==_lab_oid(exe,work))
    if level_id == "file-url":
        return (_lab_git(exe,work,"remote","get-url","origin",check=False).stdout.startswith(b"file://")
                and _lab_oid(exe,work.parent/"remote.git","refs/heads/main")==meta["local_tip"])
    if level_id == "multi-remote":
        return (state["branch"]=="main" and _lab_oid(exe,work,"HEAD")==meta["upstream_tip"]
                and _lab_oid(exe,work.parent/"remote.git","refs/heads/main")==meta["upstream_tip"])
    if level_id == "bundle":
        restored=work.parent/"restored"
        return (restored.is_dir() and _lab_git(exe,work,"bundle","verify","../backup.bundle",check=False).returncode==0
                and _lab_oid(exe,restored,"HEAD")==_lab_oid(exe,work))

    return False


LAB_LEVELS = [
    {
        "id": "commit",
        "title": "日常提交闭环",
        "desc": "查看修改 → 暂存文件 → 提交到离线仓库。",
        "goal": "把工作区里的 README.md 和 notes.txt 全部暂存并提交一次。",
        "hints": [
            "git status",
            "git diff",
            "git add -A",
            'git commit -m "完成第一次练习提交"',
        ],
        "lesson": {
            "why": "Git 不会自动保存你改的每一行。每次完成一个小改动，都需要你自己「选中要保存的文件」再「拍一张快照（commit）」。",
            "concepts": [
                "工作区（Working Tree）：你平时编辑文件的文件夹。",
                "暂存区（Staging / Index）：准备打包进下次提交的「购物车」。",
                "本地仓库（Commit）：真正拍下来的历史快照，随时能回看和撤销。",
            ],
            "breakdown": [
                ("git status", "看现在哪些文件被改了、哪些放进了购物车"),
                ("git diff", "逐行对比「还没放进购物车」的修改"),
                ("git add -A", "把全部改动（含新文件和删除）放进购物车"),
                ('git commit -m "说明"', "-m 后面写清楚「这次为什么改」，方便队友看懂"),
            ],
            "rescue": "如果手滑把不该提交的文件放进了购物车：用 git restore --staged -- 文件名 拿出来，文件本身不会丢。",
        },
    },
    {
        "id": "branch",
        "title": "分支开发（保护主分支）",
        "desc": "不在 main 直接提交，把改动带到新分支并推送。",
        "goal": "新建任务分支，提交 app.txt，并首次推送到离线远端 origin。",
        "hints": [
            "git switch -c feat/my-task",
            "git add -A",
            'git commit -m "feat: add app.txt"',
            "git push -u origin HEAD",
        ],
        "lesson": {
            "why": "多人协作时，main 相当于团队公认的「稳定版」。如果大家都在 main 上直接改，很容易互相覆盖；每人开一条自己的分支各干各的，最后再合并才安全。",
            "concepts": [
                "分支（Branch）：相当于一条独立的时间线，改坏了也不影响 main。",
                "命名习惯：feat/功能名（新功能）、fix/问题名（修 bug）、docs/说明（改文档）。",
                "跟踪关系（upstream）：把本地分支和远端分支绑定，以后直接 git push 就行。",
            ],
            "breakdown": [
                ("git switch -c feat/my-task", "-c 表示新建并立刻切过去；未提交的改动会跟着带走"),
                ("git push -u origin HEAD", "-u 记录跟踪关系；origin 是远端别名；HEAD 代表你当前所在分支"),
            ],
            "rescue": "如果分支名起错了：在当前分支运行 git branch -m 新名字 即可直接重命名。",
        },
    },
    {
        "id": "stash",
        "title": "临时收起修改（stash）",
        "desc": "改到一半要切分支或拉代码，先把现场收起来。",
        "goal": "把工作区的未提交修改（含新文件）收进 stash，让 git status 恢复干净，并保留储藏记录。",
        "hints": [
            'git stash push -u -m "收起实验改动"',
            "git status",
            "git stash list",
        ],
        "lesson": {
            "why": "改到一半，队友催你切分支修紧急 bug，或者必须先 pull——但未提交的改动会挡路。stash 就是「把桌面的东西临时收进抽屉」，回头再原样取出。",
            "concepts": [
                "stash（储藏）：把工作区和暂存区的改动打包存起来，工作区瞬间回到干净状态。",
                "stash list：抽屉清单；stash@{0} 永远是最新收进去的那条。",
                "stash pop：取出最近一条并从清单删除；想留备份用 stash apply（取出但保留记录）。",
            ],
            "breakdown": [
                ('git stash push -u -m "说明"', "-u 把新文件（未跟踪）也一起收进去；-m 写清这是哪批改动，方便之后在 list 里认出来"),
                ("git status", "确认工作区已经干净"),
                ("git stash list", "看到刚收起的那条记录"),
                ("git stash apply", "取回改动并保留 stash 备份，核对后再手动 drop"),
            ],
            "rescue": "优先 apply 而不是 pop：检查恢复效果并完成提交后，再决定是否 drop。不要用 restore 丢弃尚未备份的工作。",
        },
    },
    {
        "id": "pull",
        "title": "拉取队友更新（落后快进）",
        "desc": "远端已有队友新提交，安全同步到本地。",
        "goal": "先用 git fetch 发现队友更新，再用 git pull --ff-only 同步到本地。",
        "hints": [
            "git fetch",
            "git status",
            "git pull --ff-only",
        ],
        "lesson": {
            "why": "Git 的状态显示默认只看「上次联网时的本地记忆」。队友推了新代码，你不 fetch 就永远以为自己是最新的。",
            "concepts": [
                "git fetch：只打听远端有没有新提交，绝不改动你正在写的代码。",
                "git pull --ff-only：只在「没有分叉」时把指针往前推（快进），最安全。",
                "养成习惯：每天开工前先 fetch 一下，少踩一半协作坑。",
            ],
            "breakdown": [
                ("git fetch", "更新远端快照到本地（之后 git status 就会告诉你落后几个提交）"),
                ("git pull --ff-only", "--ff-only 确保一旦发生分叉就停下来提醒你，不会悄悄乱合并"),
            ],
            "rescue": "如果 pull 提示会覆盖你的未提交改动：先 git stash push -u 收起改动，拉完再 git stash apply。",
        },
    },
    {
        "id": "diverged",
        "title": "推送被拒与分叉处理",
        "desc": "你和队友同时提交了 main，体验拒绝→对比→合并→推送。",
        "goal": "解决分叉并把合并后的结果推送到离线远端 origin（不强推）。",
        "hints": [
            "git push   （先看看真实的被拒提示和中文诊断）",
            "git fetch",
            'git log --oneline --left-right "HEAD...@{upstream}"',
            "git pull --no-rebase",
            "git push",
        ],
        "lesson": {
            "why": "你和队友从同一个起点出发，各自提交了新东西，历史就分成了两条岔路（分叉）。Git 拒绝推送是在保护队友的提交不被你覆盖。",
            "concepts": [
                "non-fast-forward：远端不是你历史的前一步，不能直接盖上去。",
                "--left-right 视图：< 表示只有你本地有的提交，> 表示只有队友远端有的提交。",
                "合并（merge）：把两条岔路重新汇成一个提交，双方历史都完整保留。",
            ],
            "breakdown": [
                ("git fetch", "把队友的提交先拉回来放到 origin/main"),
                ('git log --oneline --left-right "HEAD...@{upstream}"', "清楚对比你和队友各自改了什么"),
                ("git pull --no-rebase", "明确用合并方式把两边汇合，不会重写历史"),
                ("git push", "历史已经包含队友的提交了，这次就能顺利推送"),
            ],
            "rescue": "千万不要用 git push --force 强推！合并中如果出现冲突，进入下一关练习怎么解决。",
        },
    },
    {
        "id": "conflict",
        "title": "合并冲突实战",
        "desc": "清除真实冲突标记、暂存文件并完成合并提交。",
        "goal": "修复 README.md 的冲突标记（可按 e 用编辑器打开），暂存后完成合并。",
        "hints": [
            "git diff --name-only --diff-filter=U",
            "输入 e 打开 README.md，删掉 <<<<<<< / ======= / >>>>>>> 行，保留想要的内容并保存",
            "git add -- README.md",
            "git merge --continue",
        ],
        "lesson": {
            "why": "你和队友都改了同一文件的同一行，Git 怕猜错逻辑，只好把两边内容都放进文件里，交给你决定最终留什么。",
            "concepts": [
                "<<<<<<< HEAD 到 ======= 之间：你当前分支（HEAD）写的版本。",
                "======= 到 >>>>>>> origin/main 之间：队友（要合并进来）的版本。",
                "解决冲突本质就是：像改普通文本一样，把这三行标记删掉，只留正确的最终代码。",
            ],
            "breakdown": [
                ("git diff --name-only --diff-filter=U", "-U 只列出「还没解决的冲突文件」"),
                ("e（本训练营快捷）", "直接打开沙盒里的冲突文件，改完保存关闭即可回来"),
                ("git add -- README.md", "暂存这个文件 = 通知 Git「我已经处理好它的冲突了」"),
                ("git merge --continue", "所有冲突都解决并暂存后，完成这次合并提交"),
            ],
            "rescue": "如果改乱了想回到合并前：运行 git merge --abort，一切会恢复成合并前的干净状态。",
        },
    },
    {
        "id": "undo",
        "title": "安全撤销（误暂存 / 误提交）",
        "desc": "撤回未推送的误提交并取消暂存，绝不丢文件内容。",
        "goal": "撤回刚才误提交的 commit（保留 wrong.txt 内容），并取消暂存 wrong.txt。",
        "hints": [
            "git log --oneline -n 3",
            "git reset --soft HEAD~1",
            "git status",
            "git restore --staged -- wrong.txt",
            "git status",
        ],
        "lesson": {
            "why": "新手最常慌的场景就是「哎呀我刚不小心 commit 了不该提交的调试文件」。其实只要还没 push，撤销非常安全。",
            "concepts": [
                "HEAD~1：当前最新提交的「上一个提交」。",
                "reset --soft：只撤销提交记录，文件内容和暂存状态都原封不动留着。",
                "restore --staged：只把文件从购物车（暂存区）拿出来，本地改动不丢。",
            ],
            "breakdown": [
                ("git log --oneline -n 3", "先看清楚最新几条提交，确认确实要撤回最上面那条"),
                ("git reset --soft HEAD~1", "撤回最后一次本地提交，wrong.txt 会回到暂存区"),
                ("git restore --staged -- wrong.txt", "把 wrong.txt 移出暂存区（keep.txt 继续留在暂存区）"),
            ],
            "rescue": "误用 reset --hard 才危险；本关用的是 --soft 和 --staged，随时都能重新 add / commit。",
        },
    },
]


def _new_level(id_,title,desc,goal,commands,why,concepts,rescue,group,edit_file=None):
    level={"id":id_,"title":title,"desc":desc,"goal":goal,"hints":[c for c,_ in commands],
           "commands":[c for c,_ in commands if c.startswith("git ")],"group":group,
           "lesson":{"why":why,"concepts":concepts,"breakdown":commands,"rescue":rescue}}
    if edit_file: level["edit_file"]=edit_file
    return level


LAB_LEVELS.extend([
    _new_level("rebase","变基与冲突恢复","把未发布的功能提交移到最新主线。","解决冲突后完成变基，保留功能内容和远端历史。",[
      ("git fetch origin","更新远端跟踪引用"),("git rebase origin/main","将当前未发布提交依次重放到远端 main"),("git status","检查冲突与变基状态"),("e","编辑 README.md，保留双方有用内容"),("git add -- README.md","确认已解决"),("git rebase --continue","完成重放"),("git log --oneline --graph --all","检查历史")],
      "在个人功能分支提交后队友更新了主线，通常可在发布前整理历史。",
      ["rebase 会生成新的提交 ID；只对未共享的个人历史使用。","冲突中的 HEAD/ours 是新的基线，theirs 是被重放的提交，不要按作者名盲选。"],
      "不确定就 git rebase --abort，先比较并备份；不要对共享 main 强推。","进阶"),
    _new_level("cherry-pick","跨分支移植指定提交","只把 fix/source 的修复带到 main。","在 main 保留原有文件，并新增 fix.txt。",[
      ("git log --oneline --all","找到修复提交及目标分支"),("git cherry-pick fix/source","把修复提交的差异应用到当前分支"),("git status","确认干净"),("git log --oneline --graph --all","检查两条分支")],
      "例如 HALCON 与 OCV 分支共用小修复，不必合并整条分支。",
      ["cherry-pick 只应用指定提交，不包含其所有祖先。","有依赖时先核对差异和测试。"],"冲突时 git cherry-pick --abort 或按提示修复后 --continue。","进阶"),
    _new_level("revert","撤销已经推送的错误提交","用反向提交修复共享历史。","回滚 bad.txt，并把反向提交推到离线服务器。",[
      ("git log --oneline -n 3","确认错误是最新提交"),("git revert --no-edit HEAD","生成反向的新提交，不擦除历史"),("git status","核对"),("git push","推送修复")],
      "已经发布的提交可能被队友引用，重写它会破坏协作。",
      ["revert 保留原提交和反向记录。","合并提交的 revert 需要确认主线父提交，不能随意猜 -m。"],"冲突可 git revert --abort，检查上下文再执行。","进阶"),
    _new_level("reflog","恢复误删的分支","从 HEAD 移动记录找回丢失的提交。","创建 recovered 分支，指向练习中丢失的提交。",[
      ("git reflog","定位刚刚离开的提交（HEAD@{1}）"),('git branch recovered "HEAD@{1}"',"只创建救援分支，不移动当前 main"),("git log --oneline recovered","确认内容")],
      "误删分支或回退后，只要提交对象尚存在，就可能从本机引用日志找回。",
      ["reflog 是本地记录，不一定存在于远端，也会过期。","先创建救援引用再进行其他修复。"],"先停止 gc 和清理；不要反复 reset，核对哈希后创建救援分支。","进阶"),
    _new_level("bisect","二分定位回归提交","根据可复现的 PASS/FAIL 找到首次失败。","用 bisect 判定真正的首个坏提交，完成后再 reset。",[
      ("git bisect start","开启二分定位"),("git bisect bad bad-end","已知坏版本"),("git bisect good good-start","已知好版本"),("git show HEAD:demo.txt","读取本轮检测结果：PASS 对应 good，FAIL 对应 bad"),("git bisect good","仅当结果 PASS 时执行"),("git bisect bad","仅当结果 FAIL 时执行"),("git bisect log","重复检测直到报告 first bad commit")],
      "不知道哪次提交破坏了功能时，不必逐个回退。",
      ["每次检测必须使用同一验收条件；不可复现时可跳过，但可能扩大候选范围。","定位提交不等于根因分析，找到后还要查差异。"],"完成或中止后 git bisect reset 回到原分支。","进阶"),
    _new_level("tag","标签与版本发布","给当前提交建立带说明的版本标签。","在本机和离线服务器都有 v1.0.0 注释标签。",[
      ('git tag -a v1.0.0 -m "Release v1.0.0"',"建立注释标签"),("git show v1.0.0","核对版本"),("git push origin v1.0.0","只推送指定标签"),("git ls-remote --tags origin","检查远端")],
      "版本标签把发布物绑定到确切提交，便于回滚和查证。",
      ["Tag 与 GitHub Release 不同：前者是 Git 引用，后者是托管平台对象。","正式版本应附构建产物哈希及测试记录。"],"发现发布问题用新标签和新版本，不要覆盖已被使用的正式标签。","项目管理"),
    _new_level("worktree","同时开发多个版本","同一仓库并存 main 和 release/test 工作目录。","创建独立工作树且 main 保持原位。",[
      ("git worktree add -b release/test ../release-worktree","共享对象库、新建分支及独立工作目录"),("git worktree list","检查路径与分支"),("git status","当前 main 仍独立")],
      "多版本编译时反复切换容易覆盖构建状态；worktree 可分开目录。",
      ["不同工作树共享 Git 历史，但各自的 HEAD、暂存区与文件独立。","不要在两个工作树同时检出同一分支。"],"练习完成后可 git worktree remove ../release-worktree；先确认该目录无未保存工作。","项目管理"),
    _new_level("submodule","子模块与固定依赖版本","在主项目中记录独立依赖仓库及确切提交。","提交 .gitmodules 和 deps/vision 的 gitlink。",[
      ("git submodule add ../dependency.git deps/vision","仅从隔离的本地依赖源克隆"),("git submodule status","核对记录的提交"),("git add .gitmodules deps/vision","暂存配置和引用"),('git commit -m "Bind dependency"',"提交宿主的依赖版本"),("git ls-tree HEAD deps/vision","确认 160000 gitlink")],
      "独立插件不应复制源码进宿主；子模块是固定依赖的一种方法。",
      ["主仓库记录的是依赖的提交，不是全部文件。","真实克隆需 git clone --recurse-submodules 或 git submodule update --init --recursive。"],"更换依赖地址时先检查 .gitmodules，再 submodule sync；不要全局允许不可信 file 传输。","项目管理"),
    _new_level("ignore","构建产物与忽略规则","让 build/ 与 *.log 不进入提交，源码仍可追踪。","编辑 .gitignore 并提交，验证两个产物都被忽略。",[
      ("e","编辑 .gitignore，分别加入 build/ 和 *.log"),("git check-ignore build/output.bin","检查目录规则"),("git check-ignore debug.log","检查文件规则"),("git status --short","核对剩余文件"),("git add .gitignore","暂存"),('git commit -m "Ignore generated artifacts"',"提交规则")],
      "SDK、编译输出、设备图片和密钥不应无意进入源码历史。",
      ["gitignore 不会自动停止跟踪已提交文件，也不会清除历史。","LFS 是大文件指针和独立对象存储，不是保密工具。"],"提交前检查 git diff --staged；已泄漏密钥先吊销再评估历史清理。","项目管理",edit_file=".gitignore"),
    _new_level("bare","本地裸仓库服务器","在另一目录创建可接收 push 的裸仓库。","创建 archive.git，并将 main 推送进去。",[
      ("git init --bare -b main ../archive.git","裸仓库没有普通工作区"),("git remote add archive ../archive.git","添加本地远端名"),("git push archive main","推送对象与分支"),("git ls-remote archive","核对服务端引用")],
      "远端不等于互联网。一台电脑即可演练开发目录与仓库服务器。",
      ["工作仓库有项目文件；裸仓库保存 Git 对象及引用。","不要直接把正常工作目录作为共享推送服务器。"],"远端地址错了先 git remote -v；不要删掉本地开发仓库。","仓库与服务器"),
    _new_level("file-url","File URL 与本机远端","观察 file:// 访问与普通文件路径的区别。","经已经配置的 file:// origin 推送本地提交。",[
      ("git remote -v","确认 origin 是 file:// URI"),("git status","检查领先状态"),("git push","经 Git 的 file 传输推送"),("git ls-remote origin","核对存储端")],
      "file:// 是 Git 传输方式，不是 HTTP 服务器，也不需要互联网。",
      ["Windows 文件 URI 例如 file:///D:/repos/app.git；本例由程序生成正确 URI。","共享文件系统依赖权限及可靠锁，团队更推荐 SSH/HTTPS。"],"路径有空格应加引号；使用 file:// 不代表能安全访问任意外部目录。","仓库与服务器"),
    _new_level("multi-remote","多个远端与双向协作","从隔离 upstream 获取更新，推送自己的 origin。","main 包含 upstream 新文件且 origin 也同步。",[
      ("git remote add upstream ../upstream.git","添加第二个本地远端"),("git remote -v","核对两个地址"),("git fetch upstream","只更新上游跟踪引用"),("git merge --ff-only upstream/main","仅快进同步"),("git push origin main","只推送到自己的远端"),("git ls-remote origin","核对")],
      "项目可以同时对接自己的服务器和上游项目，不必把两者混为一个 origin。",
      ["origin/upstream 只是本地别名，不是特殊协议。","不同远端权限、推送目标和分支保护要单独核对。"],"push 前先确认目标；禁止自动镜像到未经授权的远端。","仓库与服务器"),
    _new_level("bundle","完全离线迁移与恢复","生成 bundle 并在新目录验证可恢复。","创建备份文件，通过校验并从中克隆相同 HEAD。",[
      ("git bundle create ../backup.bundle --all","封装 refs 和可达 Git 历史"),("git bundle verify ../backup.bundle","核验 bundle"),("git clone ../backup.bundle ../restored","离线恢复到新工作目录")],
      "开发机不能联网时可以通过受控介质迁移历史。",
      ["bundle 不包含未提交/未跟踪文件、独立 LFS 对象或工作目录外 SDK。","备份必须通过实际恢复验证。"],"传输前检查权限与内容，不能把私有仓库随意复制出去。","仓库与服务器"),
])


def _pick_editor():
    nvim = which_tool("nvim")
    if nvim:
        return [nvim]
    env_editor = os.environ.get("EDITOR")
    if env_editor:
        return shlex.split(env_editor, posix=os.name != "nt")
    if os.name == "nt":
        return ["notepad.exe"]
    return [which_tool("vi") or "vi"]


def _open_conflict_file(work, state, target=None):
    conflicts = state["conflicts"] if state else []
    target = target or (conflicts[0] if conflicts else "README.md")
    full = os.path.realpath(work / target)
    root = os.path.realpath(work)
    if not (full == root or full.startswith(root + os.sep)):
        print("冲突文件路径不在沙盒内，已取消。")
        return
    if not os.path.exists(full):
        print(f"找不到文件：{target}")
        return
    editor = _pick_editor()
    print(f"\n{_dim('正在打开沙盒文件：')}{_cyan(target)} {_dim('（改完保存并关闭编辑器即可回来）')}")
    if conflicts:
        print(_dim("提示：删除 <<<<<<<、=======、>>>>>>> 标记，保留正确内容并保存。"))
    try:
        subprocess.run([*editor, full], cwd=work, check=False)
    except OSError as exc:
        print(f"无法启动编辑器 {editor[0]}：{exc}")


def _print_lab_banner(index, level, done_flag, width):
    title = _cyan_b(f"实战训练 · 第 {index + 1}/{len(LAB_LEVELS)} 关") + _dim(" · ") + _bold(level["title"])
    print(_box_top(title, width))
    status_tag = _green("✓ 已通关") if done_flag else _yellow("● 进行中")
    print(_box_row(f"{_dim('目标')}  {clip_text(level['goal'], width - 12)}", width))
    print(_box_row(f"{_dim('进度')}  {status_tag}  {_dim('· 离线沙盒，不会影响你的真实仓库')}", width))
    print(_box_bottom(width))


def _print_lab_hints(level):
    print(f"\n{_cyan_b('▸ 本关推荐步骤')} {_dim('（想看详细原理和命令拆解，输入 l）')}")
    for i, hint in enumerate(level["hints"], 1):
        print(f"  {_dim(f'{i}.')} {_highlight_cmd(hint)}")


def _print_lab_lesson(level):
    lesson = level.get("lesson")
    if not lesson:
        _print_lab_hints(level)
        return
    width = _card_width()
    print(_box_top(_cyan_b("详细讲解") + _dim(" · ") + _bold(level["title"]), width))
    print(_box_bottom(width))
    print(f"\n{_yellow_b('▸ 为什么会遇到这关？')}")
    print(f"  {lesson['why']}")
    print(f"\n{_cyan_b('▸ 核心概念（白话版）')}")
    for item in lesson["concepts"]:
        print(f"  · {item}")
    print(f"\n{_cyan_b('▸ 命令逐词拆解')}")
    for cmd, desc in lesson["breakdown"]:
        print(f"  {_highlight_cmd(cmd)}")
        print(f"    {_dim('→ ' + desc)}")
    print(f"\n{_green('▸ 做错了怎么救？')}")
    print(f"  {lesson['rescue']}")


def _select_lab_level(completed):
    while True:
        width = _card_width()
        clear_screen()
        print(_box_top(_cyan_b("githelp lab") + _dim(f" · 离线实战训练营（{len(LAB_LEVELS)} 关）"), width))
        print(_box_row(_dim(f"每关都会创建独立的本地临时仓库 + 离线远端，退出自动清理 · 已通关 {len(completed)}/{len(LAB_LEVELS)}"), width))
        last_group = None
        for i, lv in enumerate(LAB_LEVELS, 1):
            group = lv.get("group", "基础")
            if group != last_group:
                print(_box_row(_cyan_b(group), width))
                last_group = group
            mark = _green("✓") if lv["id"] in completed else _dim("·")
            print(_box_row(f"  {mark} {_cyan_b(f'[{i}]')} {_bold(lv['title'])}", width))
            print(_box_row(f"        {_dim(clip_text(lv['desc'], width - 12))}", width))
        print(_box_bottom(width))
        raw = _prompt_line(f"\n{_cyan_b('›')} 输入 1–{len(LAB_LEVELS)} 选择关卡，回车从下一未通关开始，x 清除进度，q 退出：")
        if raw is None:
            return None
        val = raw.strip().lower()
        if val in ("q", "exit"):
            return None
        if not val:
            for idx, lv in enumerate(LAB_LEVELS):
                if lv["id"] not in completed:
                    return idx
            return 0
        if val == "x":
            completed.clear()
            _lab_progress_save(completed)
            print(_dim("已清除全部通关进度。"))
            continue
        if val.isdigit():
            idx = int(val) - 1
            if 0 <= idx < len(LAB_LEVELS):
                return idx
        print(f"请输入 1–{len(LAB_LEVELS)}、x 或 q。")



def _lab_tokens(line):
    lexer = shlex.shlex(line, posix=True, punctuation_chars=";&|<>")
    lexer.whitespace_split=True
    lexer.commenters=""
    lexer.escape=""
    return list(lexer)


def lab_command_allowed(level,args):
    # Only commands explicitly taught by this lesson or bounded common
    # sandbox-local inspection/editing commands are admitted. Never allow gh,
    # arbitrary remote paths, global config, git -C, external helpers or shell.
    if not args or args[0]!="git" or len(args)<2 or any(re.fullmatch(r"[;&|<>]+", a) for a in args):
        return False
    exact = ["git status","git status --short","git diff","git diff --staged",
             "git diff --cached","git log","git log --oneline","git log --oneline -n 3",
             "git log --oneline --graph --all","git branch","git branch -vv",
             "git remote -v","git stash list","git stash apply","git stash pop",
             "git add -A","git add .","git commit --no-edit",
             "git merge --continue","git merge --abort",
             "git rebase --continue","git rebase --abort","git cherry-pick --continue",
             "git cherry-pick --abort","git revert --abort","git revert --continue",
             "git bisect reset","git fetch","git push","git pull --ff-only",
             "git pull --no-rebase","git reflog"]
    exact += [h.split("（",1)[0].strip() for h in level.get("hints",[]) if h.startswith("git ")]
    if args in [_lab_tokens(x) for x in exact]:
        return True
    if len(args)==4 and args[1:3]==["commit","-m"]:
        return True
    if len(args)==6 and args[1:5]==["stash","push","-u","-m"]:
        return True
    if len(args)==4 and args[1:3]==["switch","-c"] and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*(?:/[A-Za-z0-9][A-Za-z0-9_-]*)*",args[3]):
        return True
    if args[1]=="add":
        paths=args[2:] if args[2:3]!=["--"] else args[3:]
        # Current lesson files only, relative paths; no Git magic pathspecs.
        return bool(paths and all(re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*",p)
                    and not any(c in (".","..",".git") for c in p.split("/")) and not p.startswith("-") for p in paths))
    return False


def run_lab_line(line,level,exe,work):
    args=_lab_tokens(line)
    if not lab_command_allowed(level,args):
        print("此离线练习只允许本关推荐命令和基本仓库内操作；真实远端/gh/外部路径请在退出训练营后操作。")
        return False
    return run_args(args,exe,confirm_danger=True,show_next=True,cwd=work,env=_lab_env())


def run_lab(start_index=None):
    """Run the interactive offline Git sandbox training camp."""
    exe = which_tool("git")
    if not exe:
        print("找不到 git，请先安装并确认在 PATH 中。")
        return
    completed = _lab_progress_load()
    index = start_index

    while True:
        if index is None:
            index = _select_lab_level(completed)
            if index is None:
                return
        level = LAB_LEVELS[index]
        base_dir = tempfile.mkdtemp(prefix=f"githelp-lab-{level['id']}-")
        reset_level = False
        go_next = False
        try:
            work, meta = _lab_create_sandbox(exe, base_dir, level["id"])
            pending_cmd = None
            while True:
                state = inspect_repo(exe, cwd=work)
                done_flag = _check_lab_goal(level["id"], exe, work, meta)
                if done_flag:
                    completed.add(level["id"])
                    _lab_progress_save(completed)

                if pending_cmd is None:
                    clear_screen()
                    width = _card_width()
                    _print_lab_banner(index, level, done_flag, width)
                    print_status(state, show_files=True)
                    if done_flag:
                        print(f"\n{_green('✓ 恭喜，本关通关！')} {_dim('按 n 进入下一关，r 重练，q 退出训练营。')}")
                    else:
                        _print_lab_hints(level)
                    extra = f"  {_bold('e')} {_dim('编辑练习文件')}" if (level["id"] == "conflict" or level.get("edit_file") or (state and state["conflicts"])) else ""
                    print(
                        f"\n  {_bold('l')} {_dim('讲解')}   {_bold('h')} {_dim('提示')}   "
                        f"{_bold('s')} {_dim('刷新')}   {_bold('r')} {_dim('重置')}   "
                        f"{_bold('n')} {_dim('下一关')}   {_bold('m')} {_dim('选关')}   "
                        f"{_bold('q')} {_dim('退出')}{extra}"
                    )
                    raw = _prompt_line(f"\n{_cyan_b('lab›')} ")
                    if raw is None:
                        return
                    cmd = raw.strip()
                    if not cmd:
                        continue
                else:
                    cmd = pending_cmd
                    pending_cmd = None

                low = cmd.lower()
                if low in ("q", "exit"):
                    return
                if low in ("s", "clear", "cls"):
                    continue
                if low == "m":
                    index = None
                    break
                if low == "r":
                    reset_level = True
                    break
                if low == "n":
                    go_next = True
                    break
                if low == "l":
                    clear_screen()
                    _print_lab_lesson(level)
                elif low == "h":
                    clear_screen()
                    _print_lab_hints(level)
                elif low == "e":
                    _open_conflict_file(work, state, level.get("edit_file"))
                else:
                    clear_screen()
                    try:
                        run_lab_line(cmd, level, exe, work)
                    except (ValueError, OSError) as exc:
                        print("请检查引号、文件路径和程序权限。", exc)
                    except KeyboardInterrupt:
                        print("\n已中断。")

                done_now = _check_lab_goal(level["id"], exe, work, meta)
                if done_now:
                    completed.add(level["id"])
                    _lab_progress_save(completed)
                    print(f"\n{_green('✓ 目标已达成！本关通关！')}")
                    nxt = _prompt_line(_dim("按 n 进入下一关，回车查看本关面板，r 重练，q 退出："))
                else:
                    nxt = _prompt_line(f"\n{_dim('按回车回到本关面板，或直接输入下一条 git 命令 / l / h / e / q：')}")
                if nxt is None:
                    return
                nxt = nxt.strip()
                if nxt:
                    pending_cmd = nxt
        except (subprocess.CalledProcessError, OSError) as exc:
            index = None
            print(f"\n{_red_b('[githelp · 沙盒出错]')} 创建或运行练习沙盒失败：{exc}")
            print(_dim("临时文件已清理。请检查 git 是否可用、临时目录是否可写，然后重新选关。"))
        finally:
            _safe_rmtree(base_dir)

        if reset_level:
            continue
        if go_next:
            if index + 1 < len(LAB_LEVELS):
                index += 1
            else:
                clear_screen()
                print(f"{_green(f'✓ 已到最后一关（已通关 {len(completed)}/{len(LAB_LEVELS)}）！')} {_dim('可返回关卡列表补齐未通过的课程。')}")
                raw = _prompt_line(_dim("按回车返回关卡列表，q 退出："))
                if raw is None or raw.strip().lower() in ("q", "exit"):
                    return
                index = None


def clear_screen():
    if not bool(getattr(sys.stdout, "isatty", lambda: False)()):
        return
    sys.stdout.write("\x1b[2J\x1b[H")
    sys.stdout.flush()



def course_path():
    here=Path(__file__).resolve().parent
    for p in (here/"docs"/"GIT_COURSE.md",here.parent/"docs"/"GIT_COURSE.md"):
        if p.is_file():
            return p
    return None


def run_course(start=None):
    path=course_path()
    if path is None:
        print("找不到 GIT_COURSE.md，请重新部署最新配置。")
        return
    chapters=[x for x in re.split(r"(?=^## )",path.read_text(encoding="utf8"),flags=re.M) if x.startswith("## ")]
    if start is not None:
        if 1<=start<=len(chapters):
            print(chapters[start-1].strip())
        else:
            print("章节编号无效。")
        return
    while True:
        print("\nGit 完整课程 · 只读讲义（不会执行命令）")
        for i,chapter in enumerate(chapters,1):
            print(f"  [{i}] {chapter.splitlines()[0][3:]}")
        raw=_prompt_line("选择章节，a 查看全篇，q 退出：")
        if raw is None or raw.lower() in ("q","exit"):
            return
        if raw.lower()=="a":
            print(path.read_text(encoding="utf8"))
        elif raw.isdigit() and 1<=int(raw)<=len(chapters):
            print(chapters[int(raw)-1].strip())
        else:
            print("请输入有效章节编号。")
            continue
        wait=_prompt_line("回车返回目录，q 退出：")
        if wait is None or wait.lower() in ("q","exit"):
            return


def interactive_loop():
    git_exe = which_tool("git")
    if not git_exe:
        print("找不到 git，请先安装并确认在 PATH 中。")
        return
    has_gh = bool(which_tool("gh"))
    pending_choice = None

    while True:
        state = inspect_repo(git_exe)
        actions = build_actions(state, has_gh)
        if pending_choice is None:
            clear_screen()
            print(f"{_cyan_b('githelp')} {_dim('· 新手与多人协作向导（修改仓库/远端前都会先展示命令并请你确认）')}")
            print_status(state, show_files=True)
            print(f"\n{_cyan_b('▸ 推荐下一步')}")
            for i, act in enumerate(actions, 1):
                print(f"  {_cyan_b(f'[{i}]')} {act['label']}")
            print()
            print(
                f"  {_bold('s')} {_dim('刷新')}   "
                f"{_bold('t')} {_dim('实战练习')}   "
                f"{_bold('k')} {_dim('完整教程')}   "
                f"{_bold('c')} {_dim('协作流程')}   "
                f"{_bold('d')} {_dim('报错诊断')}   "
                f"{_bold('q')} {_dim('退出')}   "
                f"{_dim('· 也可直接输入 git / gh 命令')}"
            )
            raw = _prompt_line(f"\n{_cyan_b('›')} ")
            if raw is None:
                return
            choice = raw.strip()
            if not choice or choice.lower() in ("s", "clear", "cls"):
                continue
        else:
            choice = pending_choice
            pending_choice = None

        low = choice.lower()
        if low in ("q", "exit"):
            return
        if low in ("s", "clear", "cls"):
            continue
        if low == "t":
            run_lab()
            continue
        if low == "k":
            run_course()
            continue
        if low == "c":
            clear_screen()
            print_collab_guide(state)
        elif low == "d":
            clear_screen()
            diagnose_interactive()
        elif choice.isdigit():
            idx = int(choice)
            if 1 <= idx <= len(actions):
                clear_screen()
                try:
                    _execute_action(actions[idx - 1], git_exe, state)
                except (ValueError, OSError) as exc:
                    print("执行失败，请检查文件路径和权限。", exc)
                except KeyboardInterrupt:
                    print("\n已中断。")
            else:
                print(f"请输入 1–{len(actions)} 之间的编号。")
        else:
            clear_screen()
            try:
                run_line(choice, ask_confirm=False, confirm_danger=True, show_next=True)
            except (ValueError, OSError) as exc:
                print("请检查引号、文件路径和程序权限。", exc)
            except KeyboardInterrupt:
                print("\n已中断。")

        nxt = _prompt_line(f"\n{_dim('按回车返回主面板，或直接输入编号 / git / gh / q：')}")
        if nxt is None:
            return
        nxt = nxt.strip()
        if nxt:
            pending_choice = nxt


def _ensure_utf8_output():
    """Keep Chinese output intact on redirect/pipe (Windows defaults to cp1252)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass


def main():
    _ensure_utf8_output()
    _enable_windows_vt()
    if len(sys.argv) == 3 and sys.argv[1] == "--once":
        try:
            run_line(sys.argv[2])
        except (ValueError, OSError) as exc:
            print("请检查引号、文件路径和程序权限。", exc)
        except KeyboardInterrupt:
            pass
        return
    if len(sys.argv) == 2 and sys.argv[1] == "--status":
        git_exe = which_tool("git")
        if not git_exe:
            print("找不到 git，请先安装并确认在 PATH 中。")
            return
        print_status(inspect_repo(git_exe), show_files=True)
        return
    if len(sys.argv) == 2 and sys.argv[1] == "--diagnose":
        diagnose_interactive()
        return
    if len(sys.argv) >= 2 and sys.argv[1] == "--course":
        chapter=int(sys.argv[2]) if len(sys.argv)==3 and sys.argv[2].isdigit() else None
        run_course(chapter)
        return
    if len(sys.argv) >= 2 and sys.argv[1] == "--lab":
        start = None
        if len(sys.argv) >= 3 and sys.argv[2].isdigit():
            n = int(sys.argv[2])
            if 1 <= n <= len(LAB_LEVELS):
                start = n - 1
        try:
            run_lab(start_index=start)
        except (EOFError, KeyboardInterrupt):
            return
        return
    if len(sys.argv) == 2 and sys.argv[1] == "--collab":
        git_exe = which_tool("git")
        print_collab_guide(inspect_repo(git_exe) if git_exe else None)
        return
    try:
        interactive_loop()
    except (EOFError, KeyboardInterrupt):
        return


if __name__ == "__main__":
    main()
