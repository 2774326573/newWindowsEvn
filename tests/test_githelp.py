import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("githelp", Path(__file__).resolve().parents[1] / "scripts/githelp.py")
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


class GitHelpTests(unittest.TestCase):
    def test_advice(self):
        for message, expected in [
            ("not a git repository", "项目目录"),
            ("fatal: pathspec 'demo' did not match any files", "git status"),
            ("rejected (non-fast-forward)", "git fetch"),
            ("CONFLICT (content)", "git diff"),
            ("could not apply 123", "git rebase"),
            ("gh auth login", "gh auth status"),
            ("GH013: Repository rule violations", "规则"),
            ("HTTP 403", "权限"),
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
    @patch.object(helper, 'next_steps')
    def test_quotes(self, guidance, popen, which):
        proc = popen.return_value.__enter__.return_value
        proc.stdout = None
        proc.wait.return_value = 0
        helper.run_line('git commit -m "two words"')
        self.assertEqual(popen.call_args[0][0], ["git", "commit", "-m", "two words"])

class GuidanceTests(unittest.TestCase):
    def test_local_round_trip(self):
        import subprocess
        import sys
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            repo = root / "local"
            remote = root / "remote.git"
            subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
            subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, capture_output=True)

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=repo).strip()

            def guide(command):
                return subprocess.check_output(
                    [sys.executable, "-I", "-X", "utf8", helper.__file__, "--once", command],
                    cwd=repo, encoding="utf8")

            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            git("config", "commit.gpgSign", "false")
            git("remote", "add", "origin", str(remote))
            (repo / "lazy-lock.json").write_text("{}")
            (repo / "two words.txt").write_text("test")
            output = guide("git diff")
            self.assertIn('git add -- "lazy-lock.json"', output)
            self.assertIn("git add -A", output)
            self.assertEqual(git("ls-files"), b"")
            output = guide('git add -- "lazy-lock.json"')
            self.assertIn('git add -- "two words.txt"', output)
            self.assertIn("git diff --staged", output)
            self.assertIn("git commit -m", guide("git add -A"))
            self.assertIn("git push -u origin HEAD", guide('git commit -m "initial"'))
            self.assertIn("无需推送", guide("git push -u origin HEAD"))
            (repo / "lazy-lock.json").write_text("changed")
            self.assertIn("lazy-lock.json", guide("git diff"))
            guide("git add -A")
            self.assertIn("确认后推送", guide('git commit -m "update"'))
            self.assertIn("无需推送", guide("git push"))
