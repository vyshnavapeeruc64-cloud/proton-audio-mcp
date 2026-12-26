"""Run the playback API and the official XiaoZhi MCP pipe side by side."""
import os
import signal
import subprocess
import sys
import time


def main() -> int:
    if not os.environ.get("MCP_ENDPOINT"):
        raise SystemExit("Missing required Render environment variable: MCP_ENDPOINT")
    if not os.environ.get("DEVICE_TOKEN"):
        raise SystemExit("Missing required Render environment variable: DEVICE_TOKEN")

    port = os.environ.get("PORT", "10000")
    api = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn", "control_api:app",
            "--host", "0.0.0.0", "--port", port
        ]
    )
    time.sleep(1)

    bridge = subprocess.Popen([sys.executable, "mcp_pipe.py", "audio_mcp.py"])

    def shutdown(_signum=None, _frame=None):
        for process in (bridge, api):
            if process.poll() is None:
                process.terminate()
        for process in (bridge, api):
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    try:
        return bridge.wait()
    finally:
        shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
