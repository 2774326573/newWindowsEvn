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
    def test_quotes(self, popen, which):
        proc = popen.return_value.__enter__.return_value
        proc.stdout = None
        proc.wait.return_value = 0
        helper.run_line('git commit -m "two words"')
        self.assertEqual(popen.call_args[0][0], ["git", "commit", "-m", "two words"])
