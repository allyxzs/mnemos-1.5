"""Local-first HTTP studio for inspecting and using Mnemos memory."""
import asyncio
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from mnemos.core.engine import MnemosEngineV2
from mnemos.security.sanitizer import MemoryPoisoningError

WEB = Path(__file__).with_name("web")
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.css": ("app.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}
VALID_TIERS = ("L1_WORKING", "L2_EPISODIC", "L3_SEMANTIC")


def snapshot(engine):
    nodes = sorted(engine._nodes.values(), key=lambda n: n.created_at, reverse=True)
    return {
        "count": len(nodes),
        "tiers": {tier: sum(n.tier.value == tier for n in nodes)
                  for tier in ("L1_WORKING", "L2_EPISODIC", "L3_SEMANTIC")},
        "edges": sum(map(len, engine.graph.adj.values())),
        "signed_entries": len(engine.ledger._chain),
        "root": engine.ledger.compute_state_root(),
        "integrity": engine.ledger.verify_integrity(engine._nodes),
        "conflicts": len(engine.graph.conflicts),
    }


def make_handler(engine):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _token_missing(self) -> bool:
            token = os.environ.get("MNEMOS_TOKEN")
            if not token:
                return False
            return self.headers.get("Authorization") != f"Bearer {token}"

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            if path.startswith("/api/"):
                if self._token_missing():
                    return self.reply(401, {"error": "token necessário"})
                if path == "/api/stats":
                    return self.reply(200, snapshot(engine))
                if path == "/api/memories":
                    query = parse_qs(parsed.query)
                    tier = query.get("tier", [None])[0]
                    if tier is not None and tier not in VALID_TIERS:
                        return self.reply(400, {"error": "camada inválida"})
                    try:
                        limit = int(query.get("limit", ["50"])[0])
                    except (TypeError, ValueError):
                        return self.reply(400, {"error": "limit inválido"})
                    limit = max(1, min(limit, 200))
                    nodes = sorted(engine._nodes.values(),
                                   key=lambda n: n.created_at, reverse=True)
                    if tier is not None:
                        nodes = [n for n in nodes if n.tier.value == tier]
                    return self.reply(200, [{"id": n.id, "content": n.content,
                        "tier": n.tier.value, "importance": n.importance,
                        "access_count": n.access_count, "created_at": n.created_at}
                        for n in nodes[:limit]])
                if path == "/api/graph":
                    return self.reply(200, [{"source": edge.source_id, "relation": edge.relation,
                        "target": edge.target_id, "weight": edge.weight}
                        for edges in engine.graph.adj.values() for edge in edges])
                if path == "/api/graph/paths":
                    query = parse_qs(parsed.query)
                    entity = query.get("entity", [None])[0]
                    if not entity:
                        return self.reply(400, {"error": "entity é obrigatório"})
                    try:
                        depth = int(query.get("depth", ["2"])[0])
                    except (TypeError, ValueError):
                        return self.reply(400, {"error": "depth inválido"})
                    if not 1 <= depth <= 3:
                        return self.reply(400, {"error": "depth deve estar entre 1 e 3"})
                    activation = engine.graph.spreading_activation([entity], depth=depth)
                    return self.reply(200, {"entity": entity, "activation": activation})
                if path == "/api/conflicts":
                    return self.reply(200, [c.model_dump(mode="json")
                                            for c in engine.graph.conflicts])
                return self.reply(404, {"error": "Rota desconhecida"})
            asset = ASSETS.get(path)
            if asset:
                body = (WEB / asset[0]).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", asset[1] + "; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return self.wfile.write(body)
            self.reply(404, {"error": "Rota desconhecida"})

        def do_POST(self):
            if self.path not in ("/api/remember", "/api/recall", "/api/audit"):
                return self.reply(404, {"error": "Rota desconhecida"})
            if self._token_missing():
                return self.reply(401, {"error": "token necessário"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
            except (TypeError, ValueError):
                return self.reply(400, {"error": "Content-Length inválido"})
            if size < 2 or size > 32768 or "application/json" not in self.headers.get("Content-Type", ""):
                return self.reply(400, {"error": "JSON inválido ou muito grande"})
            try:
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Objeto JSON esperado")
                if self.path == "/api/remember":
                    content = data.get("content")
                    importance = data.get("importance", 0.6)
                    if not isinstance(content, str) or len(content) > 4000:
                        raise ValueError("Conteúdo deve ter até 4000 caracteres")
                    if isinstance(importance, bool) or not isinstance(importance, (int, float)):
                        raise ValueError("Importância inválida")
                    triplets = data.get("triplets", [])
                    if not isinstance(triplets, list) or len(triplets) > 20 or any(
                        not isinstance(item, list) or len(item) != 3 or
                        any(not isinstance(part, str) or not 1 <= len(part) <= 100 for part in item)
                        for item in triplets
                    ):
                        raise ValueError("Relações devem seguir sujeito | relação | objeto")
                    node = asyncio.run(engine.remember(content, importance=importance,
                                                       triplets=[tuple(item) for item in triplets]))
                    return self.reply(201, {"id": node.id, "tier": node.tier.value})
                if self.path == "/api/recall":
                    query = data.get("query")
                    top_k = data.get("top_k", 5)
                    if not isinstance(query, str) or len(query) > 500 or isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 50:
                        raise ValueError("Consulta ou limite inválido")
                    tiers = data.get("tiers")
                    if tiers is not None:
                        if not isinstance(tiers, list) or not tiers or any(
                                not isinstance(t, str) or t not in VALID_TIERS for t in tiers):
                            raise ValueError("tiers deve listar L1_WORKING, L2_EPISODIC e/ou L3_SEMANTIC")
                    results = asyncio.run(engine.recall_details(query, top_k=top_k, tiers=tiers))
                    return self.reply(200, [{"id": row["node"].id, "content": row["node"].content,
                        "tier": row["node"].tier.value, "score": row["score"],
                        "components": row["components"]} for row in results])
                return self.reply(200, asyncio.run(engine.verify_and_heal()))
            except (ValueError, TypeError, MemoryPoisoningError, RuntimeError) as exc:
                return self.reply(400, {"error": str(exc)})

    return Handler


def serve(db_path: str | Path, port: int = 8765):
    db = Path(db_path).expanduser()
    db.parent.mkdir(parents=True, exist_ok=True)
    engine = MnemosEngineV2(db_path=db, secret_key=os.environ.get(
        "MNEMOS_SECRET_KEY", "mnemos-v2-sovereign-secret"))
    server = HTTPServer(("127.0.0.1", port), make_handler(engine))
    print(f"Mnemos Studio: http://127.0.0.1:{server.server_port}  |  DB: {db}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
