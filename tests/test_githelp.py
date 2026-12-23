import contextlib
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("githelp", Path(__file__).resolve().parents[1] / "scripts/githelp.py")
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)

# Chinese UI output must survive cp1252 consoles/pipes (Windows CI defaults).
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf8", errors="replace")
        except (OSError, ValueError):
            pass


def _state(**overrides):
    base = {
        "root": "/repo",
        "name": "repo",
        "prefix": "",
        "gitdir": "/repo/.git",
        "branch": "main",
        "oid": "abc123",
        "upstream": "origin/main",
        "has_ab": True,
        "ahead": 0,
        "behind": 0,
        "remotes": ["origin"],
        "in_progress": None,
        "conflicts": [],
        "staged": [],
        "modified": [],
        "untracked": [],
        "pending": [],
        "default_branch": "main",
        "is_main": True,
    }
    base.update(overrides)
    return base


class GitHelpTests(unittest.TestCase):
    def test_advice(self):
        for message, expected in [
            ("not a git repository", "项目目录"),
            ("Please tell me who you are", "user.name"),
            ("fatal: pathspec 'demo' did not match any files", "git status"),
            ("rejected (non-fast-forward)", "git fetch"),
            ("Need to specify how to reconcile divergent branches", "分叉"),
            ("CONFLICT (content)", "git diff"),
            ("could not apply 123", "git rebase"),
            ("gh auth login", "gh auth status"),
            ("GH013: Repository rule violations", "规则"),
            ("GH006: Protected branch update failed", "受保护的主分支"),
            ("HTTP 403", "权限"),
            ("branch 'feat/x' already exists", "已存在"),
            ("bash: gh: command not found", "PATH"),
            ("refusing to merge unrelated histories", "allow-unrelated-histories"),
            ("There was a problem with the editor", "core.editor"),
            ("You are in 'detached HEAD' state", "游离"),
            ("warning: in the working copy of 'a.txt', LF will be replaced by CRLF", "换行符"),
            ("ssl certificate problem: self-signed certificate in certificate chain", "证书"),
            ("error: failed to push some refs", "git fetch"),
        ]:
            with self.subTest(message=message):
                self.assertIn(expected, helper.advice(message, "git", 1))

    @patch("subprocess.Popen")
    @patch("builtins.print")
    def test_no_shell(self, output, popen):
        for value in ("echo hello", "git status; echo bad", "gh run list | more"):
            helper.run_line(value)
        popen.assert_not_called()

    @patch("shutil.which", return_value="git")
    @patch("subprocess.Popen")
    @patch.object(helper, "inspect_repo", return_value=None)
    @patch.object(helper, "next_steps")
    def test_quotes(self, guidance, inspect, popen, which):
        proc = popen.return_value.__enter__.return_value
        proc.stdout = None
        proc.wait.return_value = 0
        helper.run_line('git commit -m "two words"')
        self.assertEqual(popen.call_args[0][0], ["git", "commit", "-m", "two words"])

    def test_danger_detection(self):
        main_state = _state(branch="main", is_main=True)
        feat_state = _state(branch="feat/ui", is_main=False)

        crit = helper.danger_reason(["git", "push", "--force"], main_state)
        self.assertIsNotNone(crit)
        self.assertEqual(crit[0], "critical")
        self.assertEqual(crit[2], "FORCE")

        crit_explicit = helper.danger_reason(["git", "push", "-f", "origin", "main"], feat_state)
        self.assertIsNotNone(crit_explicit)
        self.assertEqual(crit_explicit[0], "critical")

        high_feat = helper.danger_reason(["git", "push", "--force"], feat_state)
        self.assertIsNotNone(high_feat)
        self.assertEqual(high_feat[0], "high")
        self.assertEqual(high_feat[2], "y")

        self.assertIsNotNone(helper.danger_reason(["git", "reset", "--hard"]))
        self.assertIsNotNone(helper.danger_reason(["git", "clean", "-fd"]))
        self.assertIsNone(helper.danger_reason(["git", "clean", "-nd"]))
        self.assertIsNotNone(helper.danger_reason(["git", "restore", "README.md"]))
        self.assertIsNone(helper.danger_reason(["git", "restore", "--staged", "README.md"]))
        self.assertIsNotNone(helper.danger_reason(["git", "checkout", "--", "README.md"]))
        self.assertIsNone(helper.danger_reason(["git", "checkout", "main"]))
        self.assertIsNotNone(helper.danger_reason(["git", "branch", "-D", "old"]))
        self.assertIsNone(helper.danger_reason(["git", "branch", "-d", "old"]))

    def test_gh_danger_detection(self):
        crit = helper.danger_reason(["gh", "repo", "delete", "owner/repo", "--yes"])
        self.assertIsNotNone(crit)
        self.assertEqual(crit[0], "critical")
        self.assertEqual(crit[2], "FORCE")

        high = helper.danger_reason(["gh", "release", "delete", "v1.0", "--yes"])
        self.assertIsNotNone(high)
        self.assertEqual(high[0], "high")
        self.assertEqual(high[2], "y")

        self.assertIsNotNone(helper.danger_reason(["gh", "secret", "delete", "API_KEY"]))
        self.assertIsNone(helper.danger_reason(["gh", "repo", "view"]))
        self.assertIsNone(helper.danger_reason(["gh", "pr", "create"]))
        self.assertIsNone(helper.danger_reason(["gh"]))
        self.assertIsNone(helper.danger_reason(["git", "status"]))

    def test_push_remote_delete_detection(self):
        deleted = helper.danger_reason(["git", "push", "origin", "--delete", "feat/x"])
        self.assertIsNotNone(deleted)
        self.assertEqual(deleted[0], "high")
        self.assertIsNotNone(helper.danger_reason(["git", "push", "origin", ":feat/x"]))
        self.assertIsNone(helper.danger_reason(["git", "push"]))
        self.assertIsNone(helper.danger_reason(["git", "push", "origin", "HEAD"]))
        self.assertIsNone(helper.danger_reason(["git", "push", "-u", "origin", "feat/x"]))

    @patch("subprocess.Popen")
    def test_gh_danger_cancel_prevents_execution(self, popen):
        with patch("shutil.which", return_value="gh"), \
                patch("builtins.input", return_value=""), \
                contextlib.redirect_stdout(io.StringIO()):
            ok = helper.run_line("gh repo delete owner/repo --yes")
        self.assertFalse(ok)
        popen.assert_not_called()

    def test_parse_selection(self):
        self.assertEqual(helper._parse_selection("1 3 5-8", 10), [1, 3, 5, 6, 7, 8])
        self.assertEqual(helper._parse_selection("8-6", 10), [6, 7, 8])
        self.assertEqual(helper._parse_selection("3 3 2", 10), [2, 3])
        self.assertIsNone(helper._parse_selection("0", 10))
        self.assertIsNone(helper._parse_selection("11", 10))
        self.assertIsNone(helper._parse_selection("abc", 10))
        self.assertIsNone(helper._parse_selection("", 10))

    def test_confirm_command_safety(self):
        danger = ("critical", "overwrite main", "FORCE", "use PR")
        with patch("builtins.input", return_value="y"), contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(helper.confirm_command(["git", "push", "-f"], danger=danger))
        with patch("builtins.input", return_value="FORCE"), contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(helper.confirm_command(["git", "push", "-f"], danger=danger))
        with patch("builtins.input", return_value=""), contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(helper.confirm_command(["git", "commit", "-m", "hi"], ask_confirm=True))
        with patch("builtins.input", return_value="y"), contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(helper.confirm_command(["git", "commit", "-m", "hi"], ask_confirm=True))

    def test_build_actions_collaboration_states(self):
        dirty_main = _state(branch="main", is_main=True, modified=["app.py"], pending=["app.py"])
        labels = [a["label"] for a in helper.build_actions(dirty_main, has_gh=True)]
        self.assertTrue(any("新建任务分支" in l for l in labels))
        self.assertTrue(any("暂存" in l for l in labels))

        conflict_state = _state(in_progress="merge", conflicts=["README.md"])
        labels = [a["label"] for a in helper.build_actions(conflict_state, has_gh=True)]
        self.assertTrue(any("冲突" in l for l in labels))
        self.assertTrue(any("merge --abort" in l for l in labels))

        diverged = _state(ahead=2, behind=3)
        labels = [a["label"] for a in helper.build_actions(diverged, has_gh=True)]
        self.assertTrue(any("分叉" in l for l in labels))

        behind = _state(behind=4)
        labels = [a["label"] for a in helper.build_actions(behind, has_gh=True)]
        self.assertTrue(any("pull --ff-only" in l for l in labels))

        synced_feat = _state(branch="feat/login", upstream="origin/feat/login", is_main=False)
        labels = [a["label"] for a in helper.build_actions(synced_feat, has_gh=True)]
        self.assertTrue(any("gh pr create" in l for l in labels))

    def test_print_status_and_collab_guide(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            helper.print_status(_state(branch="main", is_main=True, behind=2, modified=["a.py"], untracked=["b.py"]))
            helper.print_collab_guide(_state(branch="feat/x", is_main=False, staged=["a.py"]))
        out = buf.getvalue()
        self.assertIn("主分支", out)
        self.assertIn("落后", out)
        self.assertIn("已修改未暂存 1 个", out)
        self.assertIn("新文件未跟踪 1 个", out)
        self.assertIn("多人协作标准流程", out)
        self.assertIn("你当前大概率在这里", out)

    @patch("subprocess.Popen")
    def test_danger_cancel_prevents_execution(self, popen):
        with patch("shutil.which", return_value="git"), \
                patch.object(helper, "inspect_repo", return_value=_state(branch="main", is_main=True)), \
                patch("builtins.input", return_value=""), \
                contextlib.redirect_stdout(io.StringIO()):
            ok = helper.run_line("git push --force")
        self.assertFalse(ok)
        popen.assert_not_called()

    def test_display_width_and_ansi_strip(self):
        self.assertEqual(helper.display_width("abc"), 3)
        self.assertEqual(helper.display_width("中文"), 4)
        self.assertEqual(helper.display_width("\x1b[1;36m中文abc\x1b[0m"), 7)
        clipped = helper.clip_text("这是一个很长的文件路径名", 10)
        self.assertLessEqual(helper.display_width(clipped), 10)
        self.assertTrue(clipped.endswith("…"))
        self.assertIn("git diff", helper.advice("\x1b[31mCONFLICT (content)\x1b[0m", "git", 1))

    def test_no_color_in_non_tty(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            helper.print_status(_state(branch="main", is_main=True, staged=["a.txt"]))
            helper.print_collab_guide(_state(branch="main", is_main=True))
        out = buf.getvalue()
        self.assertNotIn("\x1b[", out)
        self.assertIn("╭─", out)
        self.assertIn("╰", out)

    @patch("shutil.which", return_value="git")
    @patch("subprocess.Popen")
    @patch.object(helper, "inspect_repo", return_value=None)
    @patch.object(helper, "next_steps")
    def test_tty_git_color_injection(self, guidance, inspect, popen, which):
        proc = popen.return_value.__enter__.return_value
        proc.stdout = None
        proc.wait.return_value = 0
        with patch.object(helper, "_use_color", return_value=True):
            helper.run_line("git diff --staged")
            self.assertEqual(popen.call_args[0][0], ["git", "-c", "color.ui=always", "diff", "--staged"])
            helper.run_line("git status --porcelain")
            self.assertEqual(popen.call_args[0][0], ["git", "status", "--porcelain"])

    def test_clear_screen_and_interactive_pause(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            helper.clear_screen()
        self.assertEqual(buf.getvalue(), "")

        class FakeTTY(io.StringIO):
            def isatty(self):
                return True

        tty = FakeTTY()
        with contextlib.redirect_stdout(tty):
            helper.clear_screen()
        self.assertEqual(tty.getvalue(), "\x1b[2J\x1b[H")

        # Interactive loop clears on entry, shows collab guide, waits before returning, exits on q.
        with patch.object(helper, "which_tool", return_value="git"), \
                patch.object(helper, "inspect_repo", return_value=_state(branch="main", is_main=True)), \
                patch.object(helper, "clear_screen") as clr, \
                patch("builtins.input", side_effect=["c", "", "q"]) as mock_input, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            helper.interactive_loop()
        self.assertEqual(clr.call_count, 3)
        self.assertIn("多人协作标准流程", out.getvalue())
        self.assertIn("按回车返回主面板", mock_input.call_args_list[1][0][0])


class GuidanceTests(unittest.TestCase):
    def test_local_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            repo = root / "local"
            remote = root / "remote.git"
            subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
            subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, capture_output=True)

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=repo).strip()

            def guide(*cli):
                return subprocess.check_output(
                    [sys.executable, "-I", "-X", "utf8", helper.__file__, *cli],
                    cwd=repo, encoding="utf8", stdin=subprocess.DEVNULL)

            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            git("config", "commit.gpgSign", "false")
            git("remote", "add", "origin", str(remote))
            (repo / "lazy-lock.json").write_text("{}")
            (repo / "two words.txt").write_text("test")

            status_out = guide("--status")
            self.assertIn("主分支", status_out)
            self.assertIn("新文件未跟踪 2 个", status_out)

            collab_out = guide("--collab")
            self.assertIn("多人协作标准流程", collab_out)

            output = guide("--once", "git diff")
            self.assertIn('git add -- "lazy-lock.json"', output)
            self.assertIn("git add -A", output)
            self.assertIn("主分支", output)
            self.assertEqual(git("ls-files"), b"")

            output = guide("--once", 'git add -- "lazy-lock.json"')
            self.assertIn('git add -- "two words.txt"', output)
            self.assertIn("git diff --staged", output)

            self.assertIn("git commit -m", guide("--once", "git add -A"))
            self.assertIn("git push -u origin HEAD", guide("--once", 'git commit -m "initial"'))
            self.assertIn("无需推送", guide("--once", "git push -u origin HEAD"))

            (repo / "lazy-lock.json").write_text("changed")
            self.assertIn("lazy-lock.json", guide("--once", "git diff"))
            guide("--once", "git add -A")
            self.assertIn("确认推送", guide("--once", 'git commit -m "update"'))
            self.assertIn("无需推送", guide("--once", "git push"))
            self.assertIn("已取消", guide("--once", "git reset --hard"))
            self.assertEqual((repo / "lazy-lock.json").read_text(), "changed")


class LabTests(unittest.TestCase):
    def test_all_levels_completion_and_cleanup(self):
        exe = helper.which_tool("git")
        self.assertIsNotNone(exe)

        for level in helper.LAB_LEVELS:
            lid = level["id"]
            with self.subTest(level=lid):
                base = helper.tempfile.mkdtemp(prefix=f"githelp-test-{lid}-")
                try:
                    work, meta = helper._lab_create_sandbox(exe, base, lid)
                    self.assertTrue((work / ".git").is_dir())
                    self.assertFalse(helper._check_lab_goal(lid, exe, work, meta))

                    if lid == "commit":
                        helper._lab_git(exe, work, "add", "-A")
                        helper._lab_git(exe, work, "commit", "-m", "practice commit")
                    elif lid == "branch":
                        helper._lab_git(exe, work, "switch", "-c", "feat/my-task")
                        helper._lab_git(exe, work, "add", "-A")
                        helper._lab_git(exe, work, "commit", "-m", "feat: app")
                        helper._lab_git(exe, work, "push", "-u", "origin", "HEAD")
                    elif lid == "stash":
                        helper._lab_git(exe, work, "stash", "push", "-u", "-m", "practice stash")
                        self.assertFalse((work / "experiment.txt").is_file())
                    elif lid == "pull":
                        helper._lab_git(exe, work, "fetch")
                        helper._lab_git(exe, work, "pull", "--ff-only")
                    elif lid == "diverged":
                        bad_push = helper._lab_git(exe, work, "push", check=False)
                        self.assertNotEqual(bad_push.returncode, 0)
                        helper._lab_git(exe, work, "fetch")
                        helper._lab_git(exe, work, "pull", "--no-rebase")
                        helper._lab_git(exe, work, "push")
                    elif lid == "conflict":
                        self.assertTrue(helper._has_conflict_markers(work / "README.md"))
                        (work / "README.md").write_text("# Demo Project\n\nStatus: ready-together\n", encoding="utf8")
                        helper._lab_git(exe, work, "add", "--", "README.md")
                        helper._lab_git(exe, work, "commit", "--no-edit")
                    elif lid == "undo":
                        helper._lab_git(exe, work, "reset", "--soft", "HEAD~1")
                        helper._lab_git(exe, work, "restore", "--staged", "--", "wrong.txt")
                        self.assertTrue((work / "wrong.txt").is_file())

                    elif lid == "rebase":
                        helper._lab_git(exe,work,"fetch","origin")
                        self.assertNotEqual(helper._lab_git(exe,work,"rebase","origin/main",check=False).returncode,0)
                        (work/"README.md").write_text("# Demo Project\n\nStatus: ready-together\n",encoding="utf8")
                        helper._lab_git(exe,work,"add","--","README.md")
                        helper._lab_git(exe,work,"rebase","--continue")
                    elif lid == "cherry-pick":
                        helper._lab_git(exe,work,"cherry-pick","fix/source")
                    elif lid == "revert":
                        helper._lab_git(exe,work,"revert","--no-edit","HEAD")
                        helper._lab_git(exe,work,"push")
                    elif lid == "reflog":
                        helper._lab_git(exe,work,"branch","recovered","HEAD@{1}")
                    elif lid == "bisect":
                        helper._lab_git(exe,work,"bisect","start")
                        helper._lab_git(exe,work,"bisect","bad","bad-end")
                        helper._lab_git(exe,work,"bisect","good","good-start")
                        for _ in range(8):
                            if helper._check_lab_goal(lid,exe,work,meta):
                                break
                            result=helper._lab_git(exe,work,"show","HEAD:demo.txt").stdout.strip()
                            helper._lab_git(exe,work,"bisect","good" if result==b"PASS" else "bad")
                    elif lid == "tag":
                        helper._lab_git(exe,work,"tag","-a","v1.0.0","-m","Release")
                        helper._lab_git(exe,work,"push","origin","v1.0.0")
                    elif lid == "worktree":
                        helper._lab_git(exe,work,"worktree","add","-b","release/test","../release-worktree")
                    elif lid == "submodule":
                        helper._lab_git(exe,work,"submodule","add","../dependency.git","deps/vision")
                        helper._lab_git(exe,work,"add",".gitmodules","deps/vision")
                        helper._lab_git(exe,work,"commit","-m","Bind dependency")
                    elif lid == "ignore":
                        (work/".gitignore").write_text("build/\n*.log\n",encoding="utf8")
                        helper._lab_git(exe,work,"add",".gitignore")
                        helper._lab_git(exe,work,"commit","-m","Ignore artifacts")
                    elif lid == "bare":
                        helper._lab_git(exe,work,"init","--bare","-b","main","../archive.git")
                        helper._lab_git(exe,work,"remote","add","archive","../archive.git")
                        helper._lab_git(exe,work,"push","archive","main")
                    elif lid == "file-url":
                        helper._lab_git(exe,work,"push")
                    elif lid == "multi-remote":
                        helper._lab_git(exe,work,"remote","add","upstream","../upstream.git")
                        helper._lab_git(exe,work,"fetch","upstream")
                        helper._lab_git(exe,work,"merge","--ff-only","upstream/main")
                        helper._lab_git(exe,work,"push","origin","main")
                    elif lid == "bundle":
                        helper._lab_git(exe,work,"bundle","create","../backup.bundle","--all")
                        helper._lab_git(exe,work,"clone","../backup.bundle","../restored")
                    else:
                        self.fail("Unknown lab "+lid)

                    self.assertTrue(helper._check_lab_goal(lid, exe, work, meta))
                finally:
                    helper._safe_rmtree(base)
                self.assertFalse(Path(base).exists())

    def test_lessons_and_troubleshoot_metadata(self):
        self.assertEqual(len(helper.LAB_LEVELS), 20)
        level_ids = {lv["id"] for lv in helper.LAB_LEVELS}
        for lv in helper.LAB_LEVELS:
            lesson = lv.get("lesson")
            self.assertIsNotNone(lesson)
            self.assertTrue(lesson["why"])
            self.assertTrue(lesson["concepts"])
            self.assertTrue(lesson["breakdown"])
            self.assertTrue(lesson["rescue"])
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                helper._print_lab_lesson(lv)
            out = buf.getvalue()
            self.assertIn("为什么会遇到这关", out)
            self.assertIn("命令逐词拆解", out)

        for topic in helper.TROUBLESHOOT_TOPICS:
            if topic["lab_id"] is not None:
                self.assertIn(topic["lab_id"], level_ids)

    def test_lab_sandbox_command_boundary(self):
        level=helper.LAB_LEVELS[0]
        for command in ('gh repo create demo','git -C ../outside status','git config --global user.name nope','git remote add origin https://example.invalid/demo.git','git push https://example.invalid/demo.git main','git clone ../outside.git ../external','git add ../external','git -c alias.x=!echo x','git add .git/config'):
            self.assertFalse(helper.lab_command_allowed(level,helper._lab_tokens(command)), command)
        for lv in helper.LAB_LEVELS:
            for hint in lv.get("hints",[]):
                if hint.startswith("git "):
                    self.assertTrue(helper.lab_command_allowed(lv,helper._lab_tokens(hint.split("（",1)[0].strip())), hint)
        with patch.dict(os.environ,{"GIT_DIR":"outside","GIT_CONFIG_GLOBAL":"outside","GIT_ALLOW_PROTOCOL":"https"}):
            env=helper._lab_env()
            self.assertNotIn("GIT_DIR",env)
            self.assertEqual(env["GIT_CONFIG_GLOBAL"],os.devnull)
            self.assertEqual(env["GIT_ALLOW_PROTOCOL"],"file")

    def test_course_all_chapters(self):
        for chapter in range(1,16):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                helper.run_course(chapter)
            self.assertIn(f"## {chapter:02d}",out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out, patch("builtins.input",side_effect=["5","","q"]):
            helper.run_course()
        self.assertIn("局域网 Linux SSH",out.getvalue())

    def test_diagnose_interactive_topic_launches_lab(self):
        with patch.object(helper, "clear_screen"), \
                patch.object(helper, "run_lab") as mock_lab, \
                patch("builtins.input", side_effect=["1", "p"]), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            helper.diagnose_interactive(allow_lab=True)
        self.assertIn("为什么会这样", out.getvalue())
        self.assertIn("安全排查步骤", out.getvalue())
        expected_index = next(i for i, lv in enumerate(helper.LAB_LEVELS) if lv["id"] == "diverged")
        mock_lab.assert_called_once_with(start_index=expected_index)

    def test_lab_interactive_commit_and_cleanup(self):
        created = []
        real_mkdtemp = helper.tempfile.mkdtemp

        def spy_mkdtemp(*args, **kwargs):
            path = real_mkdtemp(*args, **kwargs)
            created.append(Path(path))
            return path

        with tempfile.TemporaryDirectory() as folder, \
                patch.dict(os.environ, {"GITHELP_LAB_PROGRESS": str(Path(folder) / "progress.json")}), \
                patch.object(helper.tempfile, "mkdtemp", side_effect=spy_mkdtemp), \
                patch.object(helper, "clear_screen"), \
                patch("builtins.input", side_effect=["git add -A", 'git commit -m "done"', "q"]), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            helper.run_lab(start_index=0)
        self.assertIn("目标已达成", out.getvalue())
        self.assertEqual(len(created), 1)
        self.assertFalse(created[0].exists())

    def test_lab_progress_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "progress.json"
            with patch.dict(os.environ, {"GITHELP_LAB_PROGRESS": str(path)}):
                self.assertEqual(helper._lab_progress_load(), set())
                helper._lab_progress_save({"commit", "not-a-level"})
                loaded = helper._lab_progress_load()
            self.assertEqual(loaded, {"commit"})
            self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()
