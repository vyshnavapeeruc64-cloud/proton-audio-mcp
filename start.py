"""Run the playback API, with the XiaoZhi MCP bridge enabled when configured."""
import os
import signal
import subprocess
import sys


def main() -> int:
    if not os.environ.get("DEVICE_TOKEN"):
        raise SystemExit("Missing required Render environment variable: DEVICE_TOKEN")

    port = os.environ.get("PORT", "10000")
    api = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn", "control_api:app",
            "--host", "0.0.0.0", "--port", port
        ]
    )

    bridge = None
    if os.environ.get("MCP_ENDPOINT"):
        bridge = subprocess.Popen([sys.executable, "mcp_pipe.py", "audio_mcp.py"])
        print("XiaoZhi MCP bridge started.", flush=True)
    else:
        print("MCP_ENDPOINT is not set; running API-only test mode.", flush=True)

    processes = [api] + ([bridge] if bridge is not None else [])

    def shutdown(_signum=None, _frame=None):
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    try:
        if bridge is None:
            return api.wait()
        return bridge.wait()
    finally:
        shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
