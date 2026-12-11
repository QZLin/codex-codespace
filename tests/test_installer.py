"""Exercise both installation paths without downloading Codex or using real credentials."""

import json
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
        self.bin = self.home / "mock-bin"
        self.bin.mkdir()
        npm = self.bin / "npm"
        npm.write_text('''#!/usr/bin/env bash
set -eu
mkdir -p "$HOME/.codex-cli/bin"
cat > "$HOME/.codex-cli/bin/codex" <<'MOCK'
#!/usr/bin/env python3
import json, os, sys
print(json.dumps({"args": sys.argv[1:], "token": os.environ.get("CODEX_GATEWAY_TOKEN"), "conf": os.environ.get("CODEX_CONF"), "git_env": {key: os.environ.get(key) for key in ("GITHUB_TOKEN", "GH_TOKEN", "SSH_AUTH_SOCK", "GIT_ASKPASS", "GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0")}}))
MOCK
chmod +x "$HOME/.codex-cli/bin/codex"
''')
        npm.chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("CODEX_")}
        self.env.update(HOME=str(self.home), PATH=f"{self.bin}:{os.environ['PATH']}")
        self.bundle = self.home / "standalone.sh"
        subprocess.run(["python3", str(ROOT / "scripts/build.py"), str(self.bundle)], check=True, capture_output=True)

    def install(self, script, **settings):
        return subprocess.run(["bash", str(script)], env=self.env | settings, capture_output=True, text=True)

    def launch(self, **settings):
        return subprocess.run([str(self.home / ".local/bin/codex"), "exec", "hello"], env=self.env | settings, capture_output=True, text=True)

    def test_both_installers_embed_identical_launcher_and_forward_config(self):
        conf = "test-model@test-token:gateway.example.com/v1/"
        for script in (ROOT / ".devcontainer/setup.sh", self.bundle):
            with self.subTest(script=str(script)):
                result = self.install(script, CODEX_CONF=conf)
                self.assertEqual(result.returncode, 0, result.stderr)
                launcher = self.home / ".local/bin/codex"
                self.assertEqual(launcher.read_bytes(), (ROOT / ".devcontainer/codex-launch").read_bytes())
                self.assertEqual(list((self.home / ".config/codex-codespace").iterdir()), [])
                result = self.launch(CODEX_CONF=conf)
                self.assertEqual(result.returncode, 0, result.stderr)
                output = json.loads(result.stdout)
                self.assertEqual(output["token"], "test-token")
                self.assertIsNone(output["conf"])
                self.assertIn('model="test-model"', output["args"])
                self.assertIn('model_providers.codespace_gateway.base_url="https://gateway.example.com/v1"', output["args"])
                self.assertEqual(output["args"][-2:], ["exec", "hello"])

    def test_both_installers_preserve_git_authentication_environment_and_shell_policy(self):
        git_env = {
            "GITHUB_TOKEN": "test-github-token",
            "GH_TOKEN": "test-gh-token",
            "SSH_AUTH_SOCK": "/tmp/test-agent.sock",
            "GIT_ASKPASS": "/tmp/test-askpass",
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "credential.helper",
            "GIT_CONFIG_VALUE_0": "test-helper",
        }
        conf = "test-model@test-token:gateway.example.com/v1"
        for script in (ROOT / ".devcontainer/setup.sh", self.bundle):
            with self.subTest(script=str(script)):
                result = self.install(script, CODEX_CONF=conf)
                self.assertEqual(result.returncode, 0, result.stderr)
                result = self.launch(CODEX_CONF=conf, **git_env)
                self.assertEqual(result.returncode, 0, result.stderr)
                output = json.loads(result.stdout)
                self.assertEqual(output["git_env"], git_env)
                settings = {}
                args = output["args"]
                for index, arg in enumerate(args[:-1]):
                    if arg == "-c":
                        key, value = args[index + 1].split("=", 1)
                        settings[key] = value
                self.assertEqual(settings["shell_environment_policy.inherit"], '"all"')
                self.assertEqual(settings["shell_environment_policy.ignore_default_excludes"], "true")
                self.assertEqual(settings["shell_environment_policy.exclude"], '["CODEX_GATEWAY_TOKEN"]')
                self.assertEqual(output["token"], "test-token")
                self.assertIsNone(output["conf"])

    def test_legacy_configuration_files_and_environment_override(self):
        config = self.home / ".config/codex-codespace"
        config.mkdir(parents=True)
        for name, value in {"base_url": "https://gateway.example.com/v1", "model": "file-model", "token": "file-token"}.items():
            (config / name).write_text(value + "\n")
        result = self.install(self.bundle)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.launch(CODEX_MODEL="env-model", CODEX_GATEWAY_TOKEN="env-token")
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["token"], "env-token")
        self.assertIn('model="env-model"', output["args"])

    def test_invalid_configuration_is_rejected_before_install(self):
        for conf in ("missing-separators", "model@token", "model@Bearer token:gateway.example.com/v1", "model@token:http://gateway.example.com/v1", "model@token:gateway.example.com/v1/responses"):
            with self.subTest(conf=conf):
                result = self.install(self.bundle, CODEX_CONF=conf)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.home / ".codex-cli").exists())


if __name__ == "__main__":
    unittest.main()
