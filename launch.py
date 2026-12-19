import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SERVER_SCRIPT = BASE_DIR / "server.py"
HEALTH_URL = "http://127.0.0.1:8765/api/health"


def is_server_ready() -> bool:
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=1) as resp:
            return resp.status == 200
    except Exception:
        return False


def find_browser() -> str | None:
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    return None


def main() -> None:
    no_window = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    server_proc = None

    if not is_server_ready():
        pyw = BASE_DIR / ".venv" / "Scripts" / "pythonw.exe"
        py_exe = str(pyw if pyw.exists() else sys.executable)
        server_proc = subprocess.Popen(
            [py_exe, str(SERVER_SCRIPT)],
            cwd=str(BASE_DIR),
            creationflags=no_window,
        )
        for _ in range(40):
            if is_server_ready():
                break
            time.sleep(0.3)

    browser = find_browser()
    if browser:
        profile_dir = Path(os.environ.get("LOCALAPPDATA", str(BASE_DIR))) / "Deconstruct" / "AppProfile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                browser,
                "--app=http://127.0.0.1:8765",
                f"--user-data-dir={profile_dir}",
            ]
        )
        if server_proc is not None:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=5)
            except Exception:
                server_proc.kill()
    else:
        import webbrowser

        webbrowser.open("http://127.0.0.1:8765")


if __name__ == "__main__":
    main()
