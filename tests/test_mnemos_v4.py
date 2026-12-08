"""Testes da atualização Mnemos 4.0: hash v2, CLI, filtros e API."""
import http.client
import json
import os
import sqlite3
import subprocess
import sys
import threading
from http.server import HTTPServer
from pathlib import Path

import pytest

from mnemos.core.engine import MnemosEngineV2
from mnemos.core.models import MemoryNode, MemoryTier
from mnemos.studio import make_handler

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- hash v2
@pytest.mark.asyncio
async def test_hash_v2_tampered_importance_is_detected_and_healed(tmp_path):
    db = tmp_path / "memory.db"
    engine = MnemosEngineV2(db_path=db, secret_key="chave-v4")
    node = await engine.remember("Servidor usa nftables.", importance=0.8)
    assert node.hash_version == 2
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE memory_nodes SET importance=0.1 WHERE id=?", (node.id,))
    restarted = MnemosEngineV2(db_path=db, secret_key="chave-v4")
    assert not restarted.ledger.verify_integrity(restarted._nodes)
    report = await restarted.verify_and_heal()
    assert report["healed_nodes_count"] == 1
    assert report["intact_after_healing"]
    assert restarted._nodes[node.id].importance == 0.8


@pytest.mark.asyncio
async def test_hash_v2_tampered_tier_is_detected_and_healed(tmp_path):
    db = tmp_path / "memory.db"
    engine = MnemosEngineV2(db_path=db, secret_key="chave-v4")
    node = await engine.remember("Banco usa SQLite WAL.", importance=0.7)
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE memory_nodes SET tier='L3_SEMANTIC' WHERE id=?", (node.id,))
    restarted = MnemosEngineV2(db_path=db, secret_key="chave-v4")
    assert not restarted.ledger.verify_integrity(restarted._nodes)
    report = await restarted.verify_and_heal()
    assert report["healed_nodes_count"] == 1
    assert report["intact_after_healing"]
    assert restarted._nodes[node.id].tier == MemoryTier.WORKING


@pytest.mark.asyncio
async def test_hash_v1_node_still_verifies(tmp_path):
    engine = MnemosEngineV2()
    node = MemoryNode(id="mem_v1legado", content="Nó legado v1.", hash_version=1)
    engine.ledger.append(node)
    engine._nodes[node.id] = node
    assert engine.ledger.verify_integrity(engine._nodes) is True
    node.tier = MemoryTier.SEMANTIC
    node.importance = 0.99
    assert engine.ledger.verify_integrity(engine._nodes) is True


@pytest.mark.asyncio
async def test_hash_v2_survives_restart(tmp_path):
    db = tmp_path / "memory.db"
    engine = MnemosEngineV2(db_path=db, secret_key="chave-v4")
    node = await engine.remember("Memória v2 sobrevive ao reinício.", importance=0.85)
    reloaded = MnemosEngineV2(db_path=db, secret_key="chave-v4")
    assert reloaded._nodes[node.id].hash_version == 2
    assert reloaded.ledger.verify_integrity(reloaded._nodes) is True


@pytest.mark.asyncio
async def test_schema_version_is_4(tmp_path):
    db = tmp_path / "memory.db"
    engine = MnemosEngineV2(db_path=db)
    await engine.remember("Verifica mnemos_meta.")
    with sqlite3.connect(db) as conn:
        value = conn.execute(
            "SELECT value FROM mnemos_meta WHERE key='schema_version'").fetchone()[0]
        assert value == "4"
        indexes = [row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index'").fetchall()]
        assert "idx_memory_nodes_created_at" in indexes


# ------------------------------------------------------------- filtro tier
@pytest.mark.asyncio
async def test_recall_tier_filter(tmp_path):
    engine = MnemosEngineV2(working_memory_limit=1, db_path=tmp_path / "m.db")
    first = await engine.remember("O servidor alfa usa firewall nftables.", importance=0.9)
    second = await engine.remember("O servidor beta usa firewall ebpf.", importance=0.9)
    assert engine._nodes[first.id].tier == MemoryTier.EPISODIC
    assert engine._nodes[second.id].tier == MemoryTier.WORKING
    episodic = await engine.recall_details("servidor firewall", tiers=["L2_EPISODIC"])
    assert [row["node"].id for row in episodic] == [first.id]
    working = await engine.recall_details("servidor firewall", tiers=["L1_WORKING"])
    assert [row["node"].id for row in working] == [second.id]


# --------------------------------------------------------------------- CLI
def run_cli(*args, env_extra=None):
    env = dict(os.environ)
    env.pop("MNEMOS_TOKEN", None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run([sys.executable, "-m", "mnemos.cli", *args],
                          capture_output=True, text=True, cwd=ROOT, env=env, timeout=120)


def test_cli_version():
    result = run_cli("--version")
    assert result.returncode == 0
    assert "4.0.0" in result.stdout


def test_cli_consolidate(tmp_path):
    db = tmp_path / "m.db"
    assert run_cli("remember", "--db", str(db), "--text", "Evento efêmero.",
                   "--importance", "0.2").returncode == 0
    result = run_cli("consolidate", "--db", str(db))
    assert result.returncode == 0
    report = json.loads(result.stdout)
    assert report["active_nodes"] == 1
    assert report["ledger_verified"] is True


def test_cli_restore_roundtrip_and_refusals(tmp_path):
    db = tmp_path / "m.db"
    assert run_cli("remember", "--db", str(db), "--text",
                   "Memória para restaurar.").returncode == 0
    backup = tmp_path / "backup.db"
    assert run_cli("backup", "--db", str(db), "--output", str(backup)).returncode == 0
    target = tmp_path / "restored.db"
    result = run_cli("restore", "--backup", str(backup), "--db", str(target))
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["restored_to"] == str(target)
    assert payload["nodes"] == 1
    assert payload["integrity"] is True
    # Alvo existente sem --force é recusado.
    refused = run_cli("restore", "--backup", str(backup), "--db", str(target))
    assert refused.returncode != 0
    assert "já existe" in refused.stdout
    # Com --force, passa.
    assert run_cli("restore", "--backup", str(backup), "--db", str(target),
                   "--force").returncode == 0
    # Backup corrompido é recusado.
    bad_backup = tmp_path / "bad.db"
    assert run_cli("backup", "--db", str(db), "--output", str(bad_backup)).returncode == 0
    with sqlite3.connect(bad_backup) as conn:
        conn.execute("UPDATE memory_nodes SET content='conteúdo adulterado'")
    corrupted = run_cli("restore", "--backup", str(bad_backup),
                        "--db", str(tmp_path / "never.db"))
    assert corrupted.returncode != 0
    assert "integridade" in corrupted.stdout
    assert not (tmp_path / "never.db").exists()


def test_cli_export(tmp_path):
    db = tmp_path / "m.db"
    assert run_cli("remember", "--db", str(db), "--text",
                   "Memória para exportar.", "--importance", "0.9").returncode == 0
    output = tmp_path / "export.json"
    result = run_cli("export", "--db", str(db), "--output", str(output))
    assert result.returncode == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["version"] == 4
    assert payload["exported_at"]
    assert len(payload["nodes"]) == 1
    assert payload["nodes"][0]["content"] == "Memória para exportar."
    assert isinstance(payload["edges"], list)
    # Saída existente é recusada.
    assert run_cli("export", "--db", str(db), "--output", str(output)).returncode != 0


# --------------------------------------------------------------------- API
def _serve(engine):
    handler = make_handler(engine)
    handler.log_message = lambda *_: None
    server = HTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _request(server, method, path, data=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port)
    body = json.dumps(data).encode() if data is not None else None
    hdrs = dict(headers or {})
    if body:
        hdrs.setdefault("Content-Type", "application/json")
    conn.request(method, path, body, hdrs)
    response = conn.getresponse()
    content = response.read()
    conn.close()
    return response.status, content


@pytest.mark.asyncio
async def test_api_conflicts_paths_and_memories(tmp_path, monkeypatch):
    monkeypatch.delenv("MNEMOS_TOKEN", raising=False)
    engine = MnemosEngineV2(db_path=tmp_path / "studio.db")
    await engine.remember("Servidor Alfa roda Debian 12 com nftables.", importance=0.9,
                          triplets=[("servidor_alfa", "roda_so", "debian_12"),
                                    ("debian_12", "usa_firewall", "nftables")])
    await engine.remember("Servidor Alfa foi migrado para Kali Linux.", importance=0.95,
                          triplets=[("servidor_alfa", "roda_so", "kali_linux")])
    server = _serve(engine)
    try:
        status, body = _request(server, "GET", "/api/conflicts")
        assert status == 200
        conflicts = json.loads(body)
        assert len(conflicts) == 1
        conflict = conflicts[0]
        assert conflict["subject"] == "servidor_alfa"
        assert conflict["existing_target"] == "debian_12"
        assert conflict["conflicting_target"] == "kali_linux"
        assert conflict["resolution"] == "SUPERSEDED_BY_NEWER_EVIDENCE"
        assert conflict["detected_at"]

        status, body = _request(server, "GET",
                                "/api/graph/paths?entity=servidor_alfa&depth=2")
        assert status == 200
        paths = json.loads(body)
        assert paths["entity"] == "servidor_alfa"
        assert "kali_linux" in paths["activation"]
        assert paths["activation"]["servidor_alfa"] == 1.0
        assert _request(server, "GET", "/api/graph/paths?entity=x&depth=9")[0] == 400
        assert _request(server, "GET", "/api/graph/paths")[0] == 400

        status, body = _request(server, "GET", "/api/memories?tier=L1_WORKING&limit=1")
        assert status == 200
        memories = json.loads(body)
        assert len(memories) == 1
        assert memories[0]["tier"] == "L1_WORKING"
        assert _request(server, "GET", "/api/memories?tier=L9_FALSO")[0] == 400
        assert json.loads(_request(server, "GET", "/api/stats")[1])["conflicts"] == 1
    finally:
        server.shutdown()
        server.server_close()


def test_api_token_auth(tmp_path, monkeypatch):
    monkeypatch.setenv("MNEMOS_TOKEN", "segredo-teste")
    engine = MnemosEngineV2(db_path=tmp_path / "studio.db")
    server = _serve(engine)
    try:
        assert _request(server, "GET", "/api/stats")[0] == 401
        assert _request(server, "POST", "/api/remember",
                        {"content": "Sem token."})[0] == 401
        assert _request(server, "GET", "/api/stats", headers={
            "Authorization": "Bearer errado"})[0] == 401
        auth = {"Authorization": "Bearer segredo-teste"}
        assert _request(server, "GET", "/api/stats", headers=auth)[0] == 200
        status, _ = _request(server, "POST", "/api/remember",
                             {"content": "Com token."}, headers=auth)
        assert status == 201
        # Arquivos estáticos continuam públicos.
        assert _request(server, "GET", "/")[0] == 200
        assert _request(server, "GET", "/app.js")[0] == 200
    finally:
        server.shutdown()
        server.server_close()
