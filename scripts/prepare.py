"""Gets the project ready to run. VS Code calls this before starting the server (F5).

It is safe to run again: steps that are already done are skipped or finish at once.
Uses only what comes with Python, so it works before anything is installed.
"""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def run(*args):
    subprocess.run([str(a) for a in args], cwd=ROOT, check=True)


def main():
    if not (3, 10) <= sys.version_info[:2] <= (3, 14):
        sys.exit(f"Python 3.10 to 3.14 is needed. This is {sys.version.split()[0]}. Get it from https://www.python.org/downloads/")

    if not PYTHON.exists():
        print("1. Creating the virtual environment in .venv", flush=True)
        run(sys.executable, "-m", "venv", VENV)

    wanted = hashlib.sha256((ROOT / "requirements.txt").read_bytes()).hexdigest()
    mark = VENV / "installed.txt"
    if not mark.exists() or mark.read_text() != wanted:
        print("2. Installing Django and the other packages (needs internet, about a minute)", flush=True)
        run(PYTHON, "-m", "pip", "install", "--disable-pip-version-check", "-r", "requirements.txt")
        mark.write_text(wanted)

    if not (ROOT / ".env").exists():
        print("3. Creating .env from .env.example", flush=True)
        shutil.copy(ROOT / ".env.example", ROOT / ".env")

    print("4. Updating the database", flush=True)
    run(PYTHON, "manage.py", "migrate", "--verbosity", "0")
    run(PYTHON, "manage.py", "seed_demo")
    print("\nReady. The website is at http://127.0.0.1:8000/", flush=True)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(f"\nThis step failed: {' '.join(e.cmd)}\nThe message above says why.")
