"""Entry point for the offline checks and local CampusGuard assistant."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(python, *args):
    subprocess.run(
        [str(python), "-B", *args],
        cwd=SRC,
        env={**os.environ, "PYTHONUTF8": "1", "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
             "HF_HUB_DISABLE_TELEMETRY": "1", "HF_HUB_DOWNLOAD_TIMEOUT": "180"},
        check=True,
    )


def setup():
    ollama = shutil.which("ollama")
    if not ollama:
        raise SystemExit("Install Ollama and start it before running setup.")
    if not PYTHON.exists():
        venv.create(ENV, with_pip=True)
    run(PYTHON, "-m", "pip", "install", "--only-binary=:all:", "-r", ROOT / "requirements.txt")
    run(PYTHON, "-m", "pip", "check")
    run(PYTHON, "Dependencies/models.py")
    sys.path.insert(0, str(SRC))
    from lab.model import DEFAULT
    subprocess.run([ollama, "pull", DEFAULT], check=True)
    print("Ready. Run python run.py chat")


def main():
    parser = argparse.ArgumentParser(description="CampusGuard local assistant")
    parser.add_argument("action", choices=("test", "results", "setup", "chat"))
    parser.add_argument("--question", help="Ask one question in chat mode and exit")
    args = parser.parse_args()
    if args.question is not None and args.action != "chat":
        parser.error("--question is only available with chat")
    if sys.version_info < (3, 11):
        parser.error("Use Python 3.11 or newer.")
    if args.action == "test":
        run(sys.executable, "-m", "lab", "check")
        run(sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q")
    elif args.action == "results":
        run(sys.executable, "Dependencies/recount.py")
    elif args.action == "setup":
        setup()
    else:
        if not PYTHON.is_file():
            parser.error("Run python run.py setup first.")
        question = [] if args.question is None else ["--question", args.question]
        run(PYTHON, "-m", "transfer.live", "--http", *question)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None

