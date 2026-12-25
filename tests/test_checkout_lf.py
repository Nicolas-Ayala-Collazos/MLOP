"""Protect scripts and Dockerfiles from Git CRLF conversion."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("git") and (ROOT / ".git").exists(),
                     "Requires a Git checkout")
class CheckoutLFTests(unittest.TestCase):
    def test_checkout_with_autocrlf_keeps_shell_and_dockerfiles_lf(self):
        git = ["git", "-c", "core.autocrlf=true"]
        paths = subprocess.check_output(
            git + ["ls-files", "-z", "--", "*.sh", "Dockerfile",
                   ":(glob)**/Dockerfile"], cwd=ROOT,
        )
        names = paths.decode("utf-8").rstrip("\0").split("\0")
        self.assertIn("docker/iniciar.sh", names)
        self.assertIn("Dockerfile", names)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            subprocess.run(
                git + ["checkout-index", "--force", "--stdin", "-z",
                       "--prefix=" + target.as_posix() + "/"],
                input=paths, cwd=ROOT, check=True,
            )
            for name in names:
                with self.subTest(file=name):
                    data = (target / name).read_bytes()
                    self.assertNotIn(b"\r\n", data,
                                     "CRLF introduced by Git checkout")
                    if (os.name != "nt" and name.endswith(".sh")
                            and shutil.which("bash")):
                        subprocess.run(["bash", "-n", str(target / name)],
                                       check=True)
