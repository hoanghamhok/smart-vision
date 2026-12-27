"""Run the local dashboard and its read-only Streamlit report together."""

import argparse
import json
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from urllib.request import urlopen

from smartvision.settings import PORT, REPORT_PORT, ROOT

os.chdir(ROOT)
os.environ["TMP"] = os.environ["TEMP"] = str(ROOT / "work/tmp")
os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
os.environ["STREAMLIT_SERVER_HEADLESS"] = "true"
URL = f"http://127.0.0.1:{PORT}"


def occupied(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def ready():
    try:
        with urlopen(URL + "/api/config", timeout=1) as r:
            return json.load(r).get("name") == "Smart Vision"
    except Exception:
        return False


def open_tab():
    for _ in range(150):
        if ready():
            webbrowser.open(URL)
            return
        time.sleep(0.25)


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--no-browser", action="store_true")
    args.add_argument("--stop", action="store_true")
    args.add_argument("--no-report", action="store_true")
    opts = args.parse_args()
    flag = ROOT / "work" / f"stop-{PORT}.request"
    if opts.stop:
        if ready():
            flag.touch()
            print("Đã yêu cầu Smart Vision dừng và lưu các clip còn lại.")
        return
    if occupied(PORT):
        if ready():
            if not opts.no_browser:
                webbrowser.open(URL)
            print("Smart Vision đang chạy tại", URL)
            return
        raise SystemExit(f"Cổng {PORT} đang được dùng. Đổi SMARTVISION_PORT trong .env.")
    import uvicorn

    from smartvision.api import app

    report = None
    if not opts.no_report:
        if occupied(REPORT_PORT):
            raise SystemExit(
                f"Cổng {REPORT_PORT} đang được dùng. Đổi SMARTVISION_REPORT_PORT trong .env."
            )
        report = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "report.py",
                "--server.address=127.0.0.1",
                f"--server.port={REPORT_PORT}",
                "--server.fileWatcherType=none",
                "--browser.gatherUsageStats=false",
                "--server.headless=true",
            ],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    print(f"Smart Vision   {URL}   |   Ctrl+C để dừng", flush=True)
    if not opts.no_browser:
        threading.Thread(target=open_tab, daemon=True).start()
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=PORT, access_log=False, log_level="warning")
    )
    flag.unlink(missing_ok=True)

    def watch_stop():
        while not server.should_exit:
            if flag.exists():
                flag.unlink(missing_ok=True)
                server.should_exit = True
                return
            time.sleep(1)

    threading.Thread(target=watch_stop, daemon=True).start()
    try:
        server.run()
    finally:
        if report is not None and report.poll() is None:
            report.terminate()
            report.wait(timeout=10)


if __name__ == "__main__":
    main()
