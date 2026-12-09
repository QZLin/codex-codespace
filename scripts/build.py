#!/usr/bin/env python3
"""Bundle the installer and launcher into a standalone Bash script."""

import argparse
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
LAUNCHER_LINE = 'cat "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/codex-launch" > "$LAUNCHER"\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=ROOT / "dist/codex-codespace.sh")
    args = parser.parse_args()
    installer = (ROOT / ".devcontainer/setup.sh").read_text()
    launcher = (ROOT / ".devcontainer/codex-launch").read_text()
    if installer.count(LAUNCHER_LINE) != 1:
        parser.error("installer must contain exactly one launcher copy command")
    if "LAUNCHER_SCRIPT" in launcher.splitlines():
        parser.error("launcher contains the reserved heredoc delimiter")
    bundled = installer.replace(
        LAUNCHER_LINE,
        'cat > "$LAUNCHER" <<\'LAUNCHER_SCRIPT\'\n' + launcher.rstrip("\n") + "\nLAUNCHER_SCRIPT\n",
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(bundled)
    args.output.chmod(0o755)
    print(args.output)


if __name__ == "__main__":
    main()
