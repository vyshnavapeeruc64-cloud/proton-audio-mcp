"""XiaoZhi MCP stdio <-> WebSocket bridge.

Based on the official XiaoZhi documentation's pinned mcp-calculator example:
https://github.com/78/mcp-calculator/tree/c537f71d61fd73b47d6c8955b5df6d3721acf4e4
"""
import asyncio
import logging
import os
import signal
import subprocess
import sys

import websockets
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("MCP_PIPE")
INITIAL_BACKOFF = 1
MAX_BACKOFF = 600


async def connect_with_retry(uri: str, script: str):
    attempt = 0
    backoff = INITIAL_BACKOFF
    while True:
        try:
            if attempt:
                logger.info("Retrying XiaoZhi connection in %s seconds (attempt %s)", backoff, attempt)
                await asyncio.sleep(backoff)
            await connect_to_server(uri, script)
        except Exception as exc:
            attempt += 1
            logger.warning("Bridge connection ended: %s", exc)
            backoff = min(backoff * 2, MAX_BACKOFF)


async def connect_to_server(uri: str, script: str):
    process = None
    try:
        logger.info("Connecting to XiaoZhi MCP endpoint")
        async with websockets.connect(uri, ping_interval=20, ping_timeout=20) as websocket:
            logger.info("Connected to XiaoZhi MCP endpoint")
            process = subprocess.Popen(
                [sys.executable, script],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                encoding="utf-8",
                text=True,
                bufsize=1,
                env=os.environ.copy(),
            )
            await asyncio.gather(
                pipe_websocket_to_process(websocket, process),
                pipe_process_to_websocket(process, websocket),
                pipe_process_stderr_to_terminal(process),
            )
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()


async def pipe_websocket_to_process(websocket, process):
    while True:
        message = await websocket.recv()
        if isinstance(message, bytes):
            message = message.decode("utf-8")
        process.stdin.write(message + "\n")
        process.stdin.flush()


async def pipe_process_to_websocket(process, websocket):
    while True:
        line = await asyncio.to_thread(process.stdout.readline)
        if not line:
            raise RuntimeError("MCP tool process ended its output")
        await websocket.send(line)


async def pipe_process_stderr_to_terminal(process):
    while True:
        line = await asyncio.to_thread(process.stderr.readline)
        if not line:
            return
        sys.stderr.write(line)
        sys.stderr.flush()


async def main():
    endpoint = os.environ.get("MCP_ENDPOINT", "").strip()
    if not endpoint:
        raise SystemExit("Please set the MCP_ENDPOINT environment variable.")
    if not endpoint.startswith(("ws://", "wss://")):
        raise SystemExit("MCP_ENDPOINT must be a ws:// or wss:// URL.")
    await connect_with_retry(endpoint, "audio_mcp.py")


if __name__ == "__main__":
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
