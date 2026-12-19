"""Interactive Git/GitHub assistant. Only run commands entered by the user."""
import os
import re
import shlex
import shutil
import subprocess
import sys

RULES = [
    ("not a git repository|不是一个 git 仓库", "当前目录不在仓库内。返回菜单，切换到项目目录再运行 githelp。"),
    ("not a git command|unknown command|unknown flag|unknown option|unrecognized option",
     "检查子命令或选项拼写。输入 git help -a 或 gh help 查看可用命令。"),
    ("pathspec|did not match any files", "先输入 git status --short，核对文件名、相对路径或分支。含空格的路径用双引号包住。"),
    ("no upstream branch|no tracking information", "先用 git branch -vv 和 git remote -v 核对分支及远端。确认要发布后用 git push -u origin HEAD。"),
    ("not logged|gh auth login|gh_token|authentication required|401 unauthorized", "用 gh auth status 核对登录状态。未登录时在普通终端执行 gh auth login --web，再重试。"),
    ("could not resolve|failed to connect|connection timed out|error connecting|network is unreachable", "检查网络、DNS 和代理配置。用 git remote -v 核对主机名，连接恢复后再试。"),
    ("nothing to commit|no changes added", "输入 git status --short 检查改动。需要提交时用 git add -- 文件名 暂存，再用 git diff --staged 核对。"),
    ("index.lock", "检查是否有其他 Git 操作在进行。等待其完成后重试，不要直接删除锁文件。"),
    ("gh013|repository rule violations", "查看上方具体规则。若检测到密钥，先撤销密钥并从待推送提交中清除。若要求审查，请走 PR 流程。"),
    ("rebase.*conflict|could not apply", "先用 git status 检查。修复冲突后用 git add -- <文件> 暂存，再运行 git rebase --continue。若还有冲突，重复上述步骤。需要放弃变基时先备份手动修改，再用 git rebase --abort。"),
    ("conflict|unmerged|needs merge", "运行 git status 确认操作类型，git diff --name-only --diff-filter=U 列出冲突。逐个编辑并清除冲突标记，git add -- <文件> 后复查 git status。只有合并中且冲突全部解决才用 git merge --continue；变基用 git rebase --continue。"),
    ("protected branch|gh006|gh013", "不要强推。用 git status 确认本地提交，再用 git switch -c docs-fix 创建新分支，git push -u origin docs-fix 推送，然后 gh pr create 发起审查。若提示其他规则违规，先处理规则中列出的原因。"),
    ("non-fast-forward|fetch first", "推送被拒。先运行 git status。若有改动，先提交或保存。工作区干净后运行 git fetch，再用 git status -sb 判断。仅落后可用 git pull --ff-only，已分叉先用 git log --oneline --left-right 'HEAD...@{upstream}' 检查，勿强推。"),
    ("would be overwritten|unstaged changes", "用 git status 查看改动。需要保留时可先 git stash push -u，确认保存成功后再 git pull --ff-only。更新成功后 git stash apply 恢复，检查无误前保留备份。"),
    ("authentication failed|permission denied|403|permission to|repository not found", "先用 git remote -v 核对仓库地址。HTTPS 用 gh auth status 检查账号，登录失效时 gh auth login --web。SSH 检查 ssh -T git@github.com 返回的账号。账号正确仍被拒绝时，检查仓库权限和组织 SSO。"),
    ("checks failed|workflow failed|process completed with exit code", "用 gh run list 找到失败的运行编号，再执行 gh run view <编号> --log-failed。先修复第一条失败原因，只有临时网络或服务故障才考虑重试。"),
]


def advice(text, tool, code):
    for pattern, tip in RULES:
        if re.search(pattern, text, re.I):
            return tip
    if tool == "gh":
        if code == 4:
            return "需要登录。请在普通终端运行 gh auth login --web。"
        return "检查上方报错。先用 gh auth status 确认账号，再用 gh repo view 检查目标仓库和访问权限。"
    return "先看上方第一条报错，用 git status 检查当前操作，再用 git help -a 核对子命令。"



def next_steps(exe, args):
    """Inspect local state only. Never run a suggested operation."""
    def read(*options):
        return subprocess.run([exe, "--no-optional-locks", *options], stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=8, check=True).stdout

    try:
        records = read("status", "--porcelain=v2", "-z", "--branch", "--untracked-files=all")
        prefix = read("rev-parse", "--show-prefix").decode("utf8").rstrip("\n")
    except (subprocess.SubprocessError, OSError, UnicodeError):
        print("无法读取工作区，请用 git status 检查所在目录。")
        return
    headers, pending, staged, conflicts = {}, [], 0, False
    rows = iter(records.decode("utf8", "replace").split("\0"))
    for row in rows:
        if row.startswith("# branch."):
            key, _, value = row[9:].partition(" ")
            headers[key] = value
        elif row.startswith("u "):
            conflicts = True
        elif row.startswith("? "):
            pending.append(row[2:])
        elif row.startswith(("1 ", "2 ")):
            if row.startswith("2 "):
                next(rows, None)  # original path of a rename
            staged += row[2] != "."
            if row[3] != ".":
                pending.append(row.split(" ", 9 if row[0] == "2" else 8)[-1])
    print("\n[githelp] 下一步（请自行输入）")
    if conflicts:
        print(advice("unmerged", "git", 1))
        return
    try:
        gitdir = os.fsdecode(read("rev-parse", "--absolute-git-dir").rstrip(b"\n"))
        for marker, action in (("rebase-merge", "rebase"), ("rebase-apply", "rebase"),
                               ("MERGE_HEAD", "merge"), ("CHERRY_PICK_HEAD", "cherry-pick"),
                               ("REVERT_HEAD", "revert")):
            if os.path.exists(os.path.join(gitdir, marker)):
                print(f"正在进行 {action}，先用 git status 核对进度，按 Git 提示继续。")
                return
    except (OSError, subprocess.SubprocessError):
        print("请用 git status 核对当前操作。")
        return
    if pending:
        print(f"还有 {len(pending)} 项未暂存或未跟踪。以下命令任选其一。")
        for path in pending[:5]:
            if not path.isprintable() or '"' in path or "\ufffd" in path:
                print("特殊文件名请用 git status 检查。")
                continue
            name = path[len(prefix):] if path.startswith(prefix) else ":/" + path
            if any(c in path for c in "*?[:"):
                name = ":(top,literal)" + path
            print(f'  添加单项  git add -- "{name}"')
        if len(pending) > 5:
            print("  查看其余文件  git status --short")
        print("  添加整个仓库（含删除和新文件，请先检查）  git add -A")
    if staged:
        print(f"已暂存 {staged} 项。提交只包含暂存区内容。")
        if not (args[1] == "diff" and ("--staged" in args or "--cached" in args)):
            print("  检查暂存差异  git diff --staged")
        print('  确认后提交  git commit -m "填写本次改动说明"')
    if pending or staged:
        if args[1] != "commit":
            return
    branch = headers.get("head")
    if not branch or branch == "(detached)":
        print("当前没有检出分支。先用 git branch 查看分支，确认后创建或切换分支。")
        return
    if headers.get("oid") == "(initial)":
        print("尚无提交。先创建文件，再输入 git status。")
        return
    if not headers.get("upstream"):
        try:
            remotes = read("remote").splitlines()
        except (OSError, subprocess.SubprocessError):
            remotes = []
        print("暂无跟踪分支。核对远端  git remote -v")
        if b"origin" in remotes:
            print("  确认发布当前分支到 origin  git push -u origin HEAD")
        return
    counts = headers.get("ab", "").split()
    if len(counts) != 2:
        print("无法判断上游进度。先用 git branch -vv 检查跟踪关系。")
    elif counts[1] != "-0":
        if counts[0] != "+0":
            print('分支已分叉，先比较两端提交  git log --oneline --left-right "HEAD...@{upstream}"')
        elif pending or staged:
            print("上游领先。先处理剩余改动，再检查 git status。")
        else:
            print("上游领先，确认后快进更新  git pull --ff-only")
    elif counts[0] != "+0":
        print(f"按本地记录有 {counts[0][1:]} 个提交待推送。未提交的修改不会推送。")
        print('  核对提交  git log --oneline "@{upstream}..HEAD"')
        print("  确认后推送  git push")
    else:
        print("按本地记录，当前分支与上游一致。无需推送。")



def run_line(line):
    lexer = shlex.shlex(line, posix=True, punctuation_chars=";&|<>")
    lexer.whitespace_split = True
    lexer.commenters = ""
    lexer.escape = ""
    args = list(lexer)
    if not args:
        return
    if args[0] not in ("git", "gh") or any(re.fullmatch(r"[;&|<>]+", a) for a in args):
        print("每次只输入一条 git 或 gh 命令，不支持管道、重定向或组合命令。")
        return
    tool = args[0]
    exe = shutil.which(tool + ".exe" if os.name == "nt" else tool)
    if not exe:
        print(f"找不到 {tool}，请检查安装和 PATH。")
        return
    # Keep the terminal attached for authentication and interactive editors.
    interactive = (args[1:3] in (["auth", "login"], ["auth", "refresh"]) or
                   "-i" in args or "--interactive" in args or
                   args[1:3] in (["pr", "create"], ["issue", "create"]) or
                   (args[1:2] == ["commit"] and "-m" not in args))
    tail = bytearray()
    with subprocess.Popen([exe, *args[1:]], stdout=None if interactive else subprocess.PIPE,
                          stderr=None if interactive else subprocess.STDOUT) as proc:
        try:
            if proc.stdout:
                while True:
                    chunk = proc.stdout.read1(8192)
                    if not chunk:
                        break
                    sys.stdout.buffer.write(chunk)
                    sys.stdout.buffer.flush()
                    tail.extend(chunk)
                    del tail[:-32768]
            code = proc.wait()
        except KeyboardInterrupt:
            proc.terminate()
            raise
    if code and not (code == 1 and args[1:2] == ["diff"] and
                     ("--exit-code" in args or "--quiet" in args)):
        print(f"\n[githelp · {code}] {advice(tail.decode('utf8', 'replace'), tool, code)}")

    elif tool == "git" and len(args) > 1 and args[1] in {
        "status", "diff", "add", "commit", "push", "pull", "fetch", "restore",
        "reset", "switch", "checkout", "merge", "rebase", "stash", "log", "init"
    } and "--no-index" not in args and "--help" not in args:
        next_steps(exe, args)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--once":
        try:
            run_line(sys.argv[2])
        except (ValueError, OSError) as exc:
            print("请检查引号、文件路径和程序权限。", exc)
        except KeyboardInterrupt:
            pass
        return
    print("真实执行模式 · 输入 git 或 gh 命令，可能修改仓库或远端。不要输入令牌。q 返回。")
    while True:
        try:
            line = input("请输入指令：").strip()
            if line.lower() in ("q", "exit"):
                return
            run_line(line)
        except (EOFError, KeyboardInterrupt):
            return
        except (ValueError, OSError) as exc:
            print("请检查引号、文件路径和程序权限。", exc)


if __name__ == "__main__":
    main()
