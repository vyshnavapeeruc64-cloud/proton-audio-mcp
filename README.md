# Proton Audio MCP

A small XiaoZhi MCP bridge plus an authenticated playback-command API for Proton.

## What this repository does

- Adds two XiaoZhi tools: \`play_audio\` and \`stop_audio\`.
- Stores the latest playback command in a small SQLite database.
- Exposes the current command at \`GET /api/playback\` for Proton firmware.
- Protects the device API with a bearer token.
- Provides a Render Web Service health endpoint at \`/health\`.

**Important:** MCP only queues a playback command. It does not make the ESP32-S3 decode audio by itself. Firmware changes are still required to poll \`/api/playback\`, fetch the authorized audio stream, decode a supported format, and send PCM samples to the speaker/I2S output.

This starter accepts direct HTTPS audio-stream URLs that you own or are authorized to stream. It does not extract audio from YouTube pages or download copyrighted media.

## Deploy to Render

1. In Render, create a new **Web Service** from this GitHub repository.
2. Render can use the included \`render.yaml\`. Use Python 3.12.
3. Set these environment variables in the Render service settings:
   - \`MCP_ENDPOINT\`: the WebSocket MCP endpoint for the XiaoZhi agent. Treat it like a password. Never put it in GitHub or share it in chat.
   - \`DEVICE_TOKEN\`: a long random secret used by the ESP32 to authenticate to the playback API. Render's blueprint can generate one.
   - \`PUBLIC_BASE_URL\`: the deployed service's HTTPS base URL, for example \`https://your-service.onrender.com\` (no trailing slash).
4. Deploy. Check \`https://YOUR-SERVICE/health\`; it should return JSON with \`"status":"ok"\`.
5. In the XiaoZhi Console, refresh the agent's MCP tool list. Confirm that \`play_audio\` and \`stop_audio\` appear.

The XiaoZhi endpoint is a credential. Keep it only in Render's environment variables. If it is ever exposed, follow the console's credential-management process.

## Device API

The ESP32-S3 must send this header:

\`\`\`http
Authorization: Bearer YOUR_DEVICE_TOKEN
\`\`\`

Then poll:

\`\`\`http
GET /api/playback
\`\`\`

Example response:

\`\`\`json
{
  "command_id": 1,
  "status": "playing",
  "title": "Sample audio",
  "audio_url": "https://example.com/authorized-audio.mp3",
  "updated_at": "2026-01-01 00:00:00"
}
\`\`\`

Firmware should remember the last processed \`command_id\` so it does not restart the same track on every poll. When \`status\` is \`stopped\`, stop the decoder and clear the active stream.

Supported codecs depend on the firmware decoder. Start with a direct HTTPS MP3 or AAC stream only if the firmware has a matching decoder. The current repository does not implement that ESP32 decoder yet.

## Local run

Install dependencies:

\`\`\`bash
python -m pip install -r requirements.txt
\`\`\`

Set \`MCP_ENDPOINT\` and \`DEVICE_TOKEN\`, then run:

\`\`\`bash
python start.py
\`\`\`

## Render Free plan note

A free Render web service can spin down when idle. The bridge may disconnect while the service sleeps, so this is suitable for initial testing but not guaranteed always-on playback control.

## Files

- \`audio_mcp.py\` — XiaoZhi MCP tools.
- \`mcp_pipe.py\` — WebSocket bridge based on the pinned XiaoZhi documentation example.
- \`control_api.py\` — authenticated device polling API.
- \`start.py\` — starts the API and bridge.
- \`render.yaml\` — Render deployment blueprint.
