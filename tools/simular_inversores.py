"""Fonte HTTP local de dados de inversores para demonstração e testes."""
import argparse
import json
from copy import deepcopy
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

INVERTERS = {}
LOCK = Lock()


class InverterHandler(BaseHTTPRequestHandler):
    def send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        # A configuração está na fonte de dados externa ao BVapp.
        if self.path != "/fixtures":
            return self.send_json({"error": "Rota inexistente"}, 404)
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with LOCK:
            for fixture in payload:
                INVERTERS.setdefault(fixture["code"], {}).update(fixture)
        self.send_json({"updated": len(payload)})

    def do_GET(self):
        if self.path == "/health":
            return self.send_json({"status": "ok"})
        with LOCK:
            if self.path == "/inverters":
                inventory = [
                    {field: source[field] for field in ("code", "plant", "active", "now")}
                    for source in INVERTERS.values()
                ]
                return self.send_json(inventory)
            parts = self.path.strip("/").split("/")
            source = deepcopy(INVERTERS.get(parts[1])) if len(parts) == 3 and parts[0] == "inverters" else None
        if source is None:
            return self.send_json({"error": "Inversor desconhecido"}, 404)
        operation = parts[2]
        if operation == "probe":
            if source["mode"] == "probe_timeout":
                return self.send_json({"error": "Tempo limite da comunicação"}, 504)
            online = source["mode"] != "offline"
            return self.send_json({"online": online}, 200 if online else 503)
        if operation == "reading":
            if source["mode"] in ("offline", "timeout"):
                return self.send_json({"error": source["mode"]}, 504)
            reading = {field: source[field] for field in ("power", "energy")}
            if "reading_code" in source:
                reading["code"] = source["reading_code"]
            return self.send_json(reading)
        if operation == "events":
            if source["mode"] in ("offline", "event_failure"):
                return self.send_json({"error": "Falha de comunicação"}, 503)
            return self.send_json(source["events"])
        self.send_json({"error": "Rota inexistente"}, 404)

    def log_message(self, format, *args):
        if self.server.verbose:
            super().log_message(format, *args)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--demo", action="store_true", help="Oferece três inversores de demonstração.")
    options = parser.parse_args()
    if options.demo:
        now = datetime.now(timezone.utc).isoformat()
        for code, plant, active, value in (
            ("INV-01", "Solar Alfa", True, "1225"),
            ("INV-02", "Solar Alfa", True, "1080"),
            ("INV-03", "Solar Beta", False, "750"),
        ):
            INVERTERS[code] = {
                "code": code, "plant": plant, "active": active, "now": None, "power": "8.5", "energy": value,
                "mode": "online", "events": [
                    {"occurred_at": now, "kind": "aviso", "description": "Inversor iniciado.", "severity": "Informação"},
                ],
            }
    with ThreadingHTTPServer(("127.0.0.1", options.port), InverterHandler) as server:
        server.verbose = options.verbose
        server.serve_forever()
