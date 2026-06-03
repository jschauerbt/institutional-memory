"""
Optional helper for the web UI's "Live store" toggle.

The UI in index.html works standalone (just open the file) on static demo data.
Run this server instead and the "Live store" button pulls the REAL memories from
your Managed Agents memory store — the same data inspect_memory.py prints.

Usage:
    export ANTHROPIC_API_KEY="sk-ant-..."
    python webui/serve.py            # then open http://localhost:8000

Falls back gracefully: if the API key or store id is missing, /api/memory
returns an empty list and the UI shows a toast + stays on static data.
"""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PORT = int(os.environ.get("PORT", "8000"))


def load_live_memories():
    """Return [{path, content}] from the agent's memory store, or [] on failure."""
    store_id_path = ROOT / ".memory_store_id"
    if not store_id_path.exists() or not os.environ.get("ANTHROPIC_API_KEY"):
        return []
    try:
        from anthropic import Anthropic

        client = Anthropic()
        store_id = store_id_path.read_text().strip()
        page = client.beta.memory_stores.memories.list(
            store_id, path_prefix="/", order_by="path"
        )
        out = []
        for item in page.data:
            if getattr(item, "type", "memory") != "memory":
                continue
            retrieved = client.beta.memory_stores.memories.retrieve(
                item.id, memory_store_id=store_id
            )
            out.append({"path": item.path, "content": retrieved.content or ""})
        return out
    except Exception as exc:  # noqa: BLE001 — demo helper, never crash the server
        print(f"[serve] live memory fetch failed: {exc}")
        return []


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith("/api/memory"):
            self._send(200, json.dumps({"memories": load_live_memories()}),
                       "application/json")
            return
        # serve index.html for everything else
        index = HERE / "index.html"
        if index.exists():
            self._send(200, index.read_bytes())
        else:
            self._send(404, "index.html not found")

    def log_message(self, *args):  # quieter console
        pass


if __name__ == "__main__":
    print(f"Institutional Memory UI -> http://localhost:{PORT}")
    print("  Static demo data works out of the box.")
    print("  'Live store' button pulls real memories when ANTHROPIC_API_KEY + "
          ".memory_store_id are present.")
    ThreadingHTTPServer(("", PORT), Handler).serve_forever()
