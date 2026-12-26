"""MCP tools that queue authorized HTTPS audio for Proton's firmware.

This process does not download, proxy, or extract audio. The ESP32 firmware
must poll the companion control API and implement the actual audio decoder.
"""
import ipaddress
import logging
import os
import sqlite3
from urllib.parse import urlparse

from mcp.server.fastmcp import FastMCP

logging.basicConfig(level=logging.INFO)
mcp = FastMCP("ProtonAudio")


def _db_path() -> str:
    return os.environ.get("AUDIO_DB_PATH", "/tmp/proton_audio_state.sqlite3")


def _connect():
    connection = sqlite3.connect(_db_path(), timeout=10)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS playback (
            singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
            command_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            title TEXT NOT NULL,
            audio_url TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        INSERT OR IGNORE INTO playback
        (singleton, command_id, status, title, audio_url)
        VALUES (1, 0, 'stopped', '', '')
        """
    )
    connection.commit()
    return connection


def _validate_audio_url(audio_url: str) -> str:
    if not isinstance(audio_url, str) or len(audio_url) > 2048:
        raise ValueError("Provide a valid HTTPS audio-stream URL (maximum 2048 characters).")

    parsed = urlparse(audio_url.strip())
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Only direct HTTPS audio URLs are accepted.")

    host = parsed.hostname.lower().rstrip(".")
    if host in {"localhost", "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}:
        raise ValueError(
            "This must be a direct audio-stream URL, not a YouTube page. "
            "Use audio you own or are authorized to stream."
        )
    if host.endswith(".youtube.com") or host.endswith(".youtu.be") or host.endswith(".local"):
        raise ValueError("This host is not accepted. Provide an authorized direct audio URL.")

    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address and (address.is_private or address.is_loopback or address.is_link_local or address.is_reserved):
        raise ValueError("Private or local network addresses are not accepted.")

    if parsed.username or parsed.password:
        raise ValueError("URLs containing embedded credentials are not accepted.")

    return audio_url.strip()


@mcp.tool()
def play_audio(audio_url: str, title: str = "Proton audio") -> dict:
    """Queue an authorized direct HTTPS audio stream for Proton to play.

    Accept a direct media URL, not a video-page URL. The ESP32 firmware must
    poll the Proton playback API and support the stream's audio codec.
    """
    safe_url = _validate_audio_url(audio_url)
    clean_title = (title or "Proton audio").strip()[:160]

    with _connect() as connection:
        connection.execute(
            """
            UPDATE playback
            SET command_id = command_id + 1,
                status = 'playing',
                title = ?,
                audio_url = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE singleton = 1
            """,
            (clean_title, safe_url),
        )
        row = connection.execute(
            "SELECT command_id FROM playback WHERE singleton = 1"
        ).fetchone()

    base_url = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
    poll_url = f"{base_url}/api/playback" if base_url else "Set PUBLIC_BASE_URL in Render to display the device API URL."

    return {
        "status": "queued",
        "title": clean_title,
        "command_id": row[0],
        "device_poll_url": poll_url,
        "message": (
            "Playback command queued. The ESP32-S3 must poll the device API, "
            "download the authorized stream, and decode a supported format. "
            "MCP alone does not play audio on the speaker."
        ),
    }


@mcp.tool()
def stop_audio() -> dict:
    """Stop the current Proton audio stream by sending a stop command."""
    with _connect() as connection:
        connection.execute(
            """
            UPDATE playback
            SET command_id = command_id + 1,
                status = 'stopped',
                title = '',
                audio_url = '',
                updated_at = CURRENT_TIMESTAMP
            WHERE singleton = 1
            """
        )
        row = connection.execute(
            "SELECT command_id FROM playback WHERE singleton = 1"
        ).fetchone()

    return {"status": "stopped", "command_id": row[0], "message": "Stop command queued for Proton."}


if __name__ == "__main__":
    mcp.run(transport="stdio")
