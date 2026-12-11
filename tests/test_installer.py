"""Install and launch the real npm Codex CLI without credentials or API requests."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        (self.home / ".codex").mkdir()
        # Keep host credentials and Codex configuration out of the test home.
        self.env = {
            key: value for key, value in os.environ.items()
            if not key.startswith(("CODEX_", "OPENAI_", "AZURE_OPENAI_"))
        }
        self.env.update(HOME=str(self.home), CODEX_HOME=str(self.home / ".codex"))
        self.bundle = self.home / "standalone.sh"
        subprocess.run(
            ["python3", str(ROOT / "scripts/build.py"), str(self.bundle)],
            check=True, capture_output=True, timeout=30,
        )

    def install(self, script, **settings):
        return subprocess.run(
            ["bash", str(script)], env=self.env | settings,
            capture_output=True, text=True, timeout=300,
        )

    def launch(self, *args, **settings):
        return subprocess.run(
            [str(self.home / ".local/bin/codex"), *args],
            env=self.env | settings, cwd=self.home,
            capture_output=True, text=True, timeout=30,
        )

    def test_both_installers_install_and_run_real_codex_without_api_key(self):
        for script in (ROOT / ".devcontainer/setup.sh", self.bundle):
            with self.subTest(script=str(script)):
                result = self.install(script, CODEX_OPENAI="true")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                real_binary = self.home / ".codex-cli/bin/codex"
                self.assertTrue(real_binary.is_file())
                launcher = self.home / ".local/bin/codex"
                self.assertEqual(
                    launcher.read_bytes(),
                    (ROOT / ".devcontainer/codex-launch").read_bytes(),
                )
                self.assertEqual(list((self.home / ".config/codex-codespace").iterdir()), [])
                result = self.launch("--version")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertRegex(result.stdout, r"codex-cli \d+\.\d+\.\d+")
                real_version = subprocess.run(
                    [str(real_binary), "--version"], env=self.env,
                    capture_output=True, text=True, check=True, timeout=30,
                )
                self.assertEqual(result.stdout, real_version.stdout)
                result = self.launch("--help")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("Usage:", result.stdout)
                # Unlike top-level --help, this goes through provider, model,
                # trust and shell settings before the real CLI handles help.
                for settings in (
                    {},
                    {"CODEX_CONF": "test-model@"},
                    {"CODEX_CONF": "test-model@:http://invalid/responses"},
                    {"CODEX_MODEL": "test-model", "CODEX_BASE_URL": "invalid"},
                ):
                    with self.subTest(settings=settings):
                        result = self.launch("exec", "--help", CODEX_OPENAI="true", **settings)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertIn("Usage:", result.stdout)
                # A real unauthenticated command verifies normal startup and
                # config parsing without opening a login flow or calling an API.
                result = self.launch("login", "status", CODEX_OPENAI="true")
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("Not logged in", result.stdout + result.stderr)
                self.assertFalse((self.home / ".codex/auth.json").exists())

    def test_invalid_gateway_configuration_is_rejected_before_install(self):
        for script in (ROOT / ".devcontainer/setup.sh", self.bundle):
            for conf in (
                "missing-separators", "model@token", "model@Bearer token:gateway.example.com/v1",
                "model@token:http://gateway.example.com/v1",
                "model@token:gateway.example.com/v1/responses",
            ):
                with self.subTest(script=str(script), conf=conf):
                    result = self.install(script, CODEX_CONF=conf)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse((self.home / ".codex-cli").exists())


if __name__ == "__main__":
    unittest.main()
