import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import zipfile

spec=importlib.util.spec_from_file_location("devlearn",Path(__file__).resolve().parents[1]/"scripts/devlearn.py")
learn=importlib.util.module_from_spec(spec)
spec.loader.exec_module(learn)


class DevLearnTests(unittest.TestCase):
    def test_files_and_preview_fixtures(self):
        with tempfile.TemporaryDirectory() as folder:
            root=learn.make_workspace(folder);files=root/"files"
            self.assertFalse(learn.verify_lesson("files",root)[0])
            (files/"terminal.txt").write_text("DEVLEARN_OK\n",encoding="utf8")
            self.assertTrue(learn.verify_lesson("files",root)[0])
            (files/"notes.txt").write_text("DEVLEARN_OK\n",encoding="utf8")
            self.assertTrue(learn.verify_lesson("nvim",root)[0])
            self.assertTrue((files/"preview.png").read_bytes().startswith(b"\x89PNG"))
            self.assertTrue((files/"preview.pdf").read_bytes().startswith(b"%PDF"))
            with zipfile.ZipFile(files/"preview.odt") as archive:
                self.assertIn("DevLearn Office preview",archive.read("content.xml").decode())
            self.assertFalse(learn.verify_lesson("yazi",root)[0])
            self.assertFalse(learn.verify_lesson("cmake",root)[0])
            self.assertFalse(learn.verify_lesson("xmake",root)[0])

    @unittest.skipUnless(shutil.which("rg"),"rg not installed")
    def test_real_search(self):
        with tempfile.TemporaryDirectory() as folder:
            root=learn.make_workspace(folder)
            self.assertTrue(learn.verify_lesson("search",root)[0])

    def test_progress_and_git_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"progress.json"
            git=Path(folder)/"git-progress.json"
            with patch.dict(os.environ,{"DEVLEARN_PROGRESS":str(p),"GITHELP_LAB_PROGRESS":str(git)}):
                self.assertEqual(learn.progress_load(),{})
                learn.progress_save({"files":"verified","yazi":"self-checked","invalid":"verified"})
                self.assertEqual(learn.progress_load(),{"files":"verified","yazi":"self-checked"})
                self.assertFalse(learn.verify_lesson("git",Path(folder))[0])
                git.write_text(json.dumps(["commit"]),encoding="utf8")
                self.assertTrue(learn.verify_lesson("git",Path(folder))[0])

    def test_interactive_skip_not_pass_and_manual_separate(self):
        with tempfile.TemporaryDirectory() as folder:
            root=learn.make_workspace(folder)
            with patch.dict(os.environ,{"DEVLEARN_PROGRESS":str(root/"progress.json")}), patch("builtins.input",side_effect=["s","s","a","m","q"]), contextlib.redirect_stdout(io.StringIO()):
                progress={}
                learn.run_course(root,progress,start=1)
                self.assertEqual(progress,{"yazi":"self-checked"})
            self.assertEqual(json.loads((root/"progress.json").read_text()),{"yazi":"self-checked"})

    def test_every_lesson_has_steps(self):
        with tempfile.TemporaryDirectory() as folder:
            root=learn.make_workspace(folder)
            self.assertEqual(len(learn.LESSONS),13)
            for id_,title,group,mode in learn.LESSONS:
                why,commands,check=learn.lesson_text(id_,root)
                self.assertTrue(why and commands and check)
                self.assertIn(mode,("auto","manual"))


if __name__=="__main__":
    unittest.main()
