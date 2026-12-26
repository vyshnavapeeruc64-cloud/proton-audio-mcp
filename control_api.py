"""Small authenticated HTTP API polled by Proton firmware."""
import hmac
import os
import sqlite3
from fastapi import FastAPI, Header, HTTPException, Response

app = FastAPI(title="Proton Audio Control", docs_url=None, redoc_url=None)


def _db_path() -> str:
    return os.environ.get("AUDIO_DB_PATH", "/tmp/proton_audio_state.sqlite3")


def _read_state() -> dict:
    with sqlite3.connect(_db_path(), timeout=10) as connection:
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
        row = connection.execute(
            """
            SELECT command_id, status, title, audio_url, updated_at
            FROM playback WHERE singleton = 1
            """
        ).fetchone()

    return {
        "command_id": row[0],
        "status": row[1],
        "title": row[2],
        "audio_url": row[3],
        "updated_at": row[4],
    }


def _authorize(authorization: str | None) -> None:
    expected = os.environ.get("DEVICE_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=503, detail="DEVICE_TOKEN is not configured.")
    supplied = authorization or ""
    if not hmac.compare_digest(supplied, f"Bearer {expected}"):
        raise HTTPException(status_code=401, detail="Unauthorized")


@app.get("/")
def root():
    return {"service": "Proton Audio MCP", "health": "/health"}


@app.get("/health")
def health():
    return {"status": "ok", "service": "proton-audio-mcp"}


@app.get("/api/playback")
def playback(authorization: str | None = Header(default=None), response: Response = None):
    _authorize(authorization)
    if response is not None:
        response.headers["Cache-Control"] = "no-store"
    return _read_state()
