"""Start the local inbox or run its tests using an isolated Python environment."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent


def python_environment():
    env = ROOT / ".venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        subprocess.run([sys.executable, "-m", "venv", str(env)], check=True)
    spec = (ROOT / "requirements.txt").read_bytes()
    marker = env / ".hhd-requirements"
    if not marker.exists() or marker.read_bytes() != spec:
        subprocess.run([str(python), "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")], check=True)
        marker.write_bytes(spec)
    return str(python)


def model_names():
    try:
        with urlopen("http://127.0.0.1:11434/api/tags", timeout=2) as response:
            return {entry["name"] for entry in json.load(response)["models"]}
    except (URLError, OSError):
        return None


def ensure_model():
    binary = shutil.which("ollama")
    names = model_names()
    if names is None and binary:
        kwargs = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        subprocess.Popen([binary, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kwargs)
        for _ in range(40):
            time.sleep(.5)
            names = model_names()
            if names is not None:
                break
    if names is None:
        raise SystemExit("Start the Ollama app first. Install it from https://ollama.com/download if needed.")
    if not ({"llama3.2", "llama3.2:latest"} & names):
        if not binary:
            raise SystemExit("Install the llama3.2 model in Ollama, then run this command again.")
        subprocess.run([binary, "pull", "llama3.2"], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("demo", "staff", "smoke", "test"), default="demo", nargs="?")
    parser.add_argument("--port", type=int, help="Local listener port for demo or staff")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--state-dir", type=Path, default=ROOT / ".hhd-state")
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        raise SystemExit("Use Python 3.10 or later.")
    python = python_environment()
    if args.mode == "smoke":
        loader = ("import unittest; s=unittest.TestLoader().discover('tests',pattern='test_calendar.py'); "
                  "assert s.countTestCases()>0; raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(s).wasSuccessful())")
        cmd = [python, "-c", loader]
    elif args.mode in ("demo", "staff"):
        if args.mode == "demo":
            ensure_model()
        port = args.port if args.port is not None else (8766 if args.mode == "staff" else 0)
        cmd = [python, "inbox.py", "--port", str(port), "--state-dir", str(args.state_dir.resolve())]
        if args.mode == "staff":
            cmd.append("--staff")
        if args.no_browser:
            cmd.append("--no-browser")
    else:
        ensure_model()
        cmd = [python, "-m", "unittest", "discover", "-s", "tests", "-v"]
    env = os.environ.copy()
    env["HHD_LIVE"] = "1"
    env["OLLAMA_HOST"] = "http://127.0.0.1:11434"
    try:
        return subprocess.call(cmd, cwd=ROOT, env=env)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
