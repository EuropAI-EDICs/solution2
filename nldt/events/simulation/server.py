#!/usr/bin/env python3
"""
Lokale web server voor de Rijnland MCP Events + LLM simulatie.
Serveert de HTML pagina en proxyt LLM requests naar Ollama (nemotron).

Start: python3 server.py
Open:  http://localhost:8080
"""

import json
import urllib.request
import urllib.error
from http.server import HTTPServer, SimpleHTTPRequestHandler
import os

OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "nemotron-3.5-lightning:latest"
PORT = 8888

class SimulationHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.dirname(os.path.abspath(__file__)), **kwargs)

    def do_OPTIONS(self):
        """Handle CORS preflight requests."""
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self):
        """Proxy POST requests to /api/llm naar Ollama."""
        if self.path == "/api/llm":
            self.handle_llm_request()
        else:
            self.send_error(404)

    def do_GET(self):
        """Serve GET requests, with special handling for /api/llm/status."""
        if self.path == "/api/llm/status":
            self.handle_llm_status()
        else:
            super().do_GET()

    def handle_llm_status(self):
        """Check if Ollama is available."""
        try:
            req = urllib.request.Request(
                "http://localhost:11434/api/tags",
                method="GET"
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode())
                models = [m["name"] for m in data.get("models", [])]
                self.send_json({
                    "available": True,
                    "model": OLLAMA_MODEL,
                    "model_available": OLLAMA_MODEL in models,
                    "models": models[:10]
                })
        except Exception as e:
            self.send_json({
                "available": False,
                "error": str(e),
                "model": OLLAMA_MODEL
            })

    def handle_llm_request(self):
        """Proxy LLM request naar Ollama."""
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode()

        try:
            data = json.loads(body)
            prompt = data.get("prompt", "")
            system = data.get("system", "")

            # Build Ollama chat request (think: false for nemotron to output content)
            ollama_payload = {
                "model": OLLAMA_MODEL,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt}
                ],
                "stream": False,
                "think": False,
                "options": {
                    "temperature": 0.3,
                    "num_predict": 400
                }
            }

            req = urllib.request.Request(
                OLLAMA_URL,
                data=json.dumps(ollama_payload).encode(),
                headers={"Content-Type": "application/json"},
                method="POST"
            )

            with urllib.request.urlopen(req, timeout=120) as resp:
                ollama_resp = json.loads(resp.read().decode())

            message = ollama_resp.get("message", {})
            response_text = message.get("content", "")

            self.send_json({
                "success": True,
                "response": response_text,
                "model": ollama_resp.get("model", OLLAMA_MODEL),
                "done": ollama_resp.get("done", True)
            })

        except urllib.error.URLError as e:
            self.send_json({
                "success": False,
                "error": "Ollama niet bereikbaar: " + str(e),
                "fallback": True
            }, status=503)
        except Exception as e:
            self.send_json({
                "success": False,
                "error": str(e),
                "fallback": True
            }, status=500)

    def send_json(self, data, status=200):
        """Send JSON response with CORS headers."""
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def log_message(self, format, *args):
        """Custom log format."""
        print(f"[{self.log_date_time_string()}] {args[0]}")


def main():
    server = HTTPServer(("localhost", PORT), SimulationHandler)
    print(f"=" * 60)
    print(f"  Rijnland MCP Events + LLM Simulatie Server")
    print(f"=" * 60)
    print(f"  Open in browser: http://localhost:{PORT}/simulatie_llm.html")
    print(f"  Ollama model:    {OLLAMA_MODEL}")
    print(f"  Ollama API:      {OLLAMA_URL}")
    print(f"=" * 60)
    print(f"  Druk Ctrl+C om te stoppen")
    print(f"=" * 60)

    # Check Ollama status
    try:
        req = urllib.request.Request("http://localhost:11434/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            models = [m["name"] for m in data.get("models", [])]
            if OLLAMA_MODEL in models:
                print(f"  [OK] Ollama draait, model '{OLLAMA_MODEL}' gevonden")
            else:
                print(f"  [WARN] Ollama draait, maar model '{OLLAMA_MODEL}' niet gevonden")
                print(f"         Beschikbare models: {', '.join(models[:5])}")
    except Exception as e:
        print(f"  [WARN] Ollama niet bereikbaar: {e}")
        print(f"         Start Ollama met: ollama serve")
        print(f"         Of trek het model binnen: ollama pull {OLLAMA_MODEL}")

    print()
    server.serve_forever()


if __name__ == "__main__":
    main()
