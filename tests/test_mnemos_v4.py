"""Tests for the Mnemos 4.0 additions (hash v2, CLI, Studio API, migration)."""
import hashlib
import hmac
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from mnemos import __version__
from mnemos.core.engine import MnemosEngineV2
from mnemos.core.ledger import MerkleMemoryLedger
from mnemos.core.models import MemoryNode, MemoryTier
from mnemos.studio import make_handler


@pytest.fixture()
def secret() -> str:
    return "mnemos-test-secret"


@pytest.fixture()
def engine(tmp_path: Path, secret: str) -> MnemosEngineV2:
    return MnemosEngineV2(db_path=tmp_path / "memory.db", secret_key=secret)


@pytest.mark.asyncio
async def test_hash_v2_detects_importance_tampering(engine: MnemosEngineV2) -> None:
    node = await engine.remember("Lembrete de segurança", importance=0.9)
    assert node.hash_version == 2
    engine._nodes[node.id].importance = 0.1
    assert not engine.ledger.verify_integrity(engine._nodes)
    report = await engine.verify_and_heal()
    assert report["intact_after_healing"] and report["healed_nodes_count"] == 1
    assert engine._nodes[node.id].importance == 0.9


@pytest.mark.asyncio
async def test_hash_v2_detects_tier_tampering(engine: MnemosEngineV2) -> None:
    node = await engine.remember("Lembrete de segurança", importance=0.9)
    engine._nodes[node.id].tier = MemoryTier.L3_SEMANTIC
    assert not engine.ledger.verify_integrity(engine._nodes)
    report = await engine.verify_and_heal()
    assert report["intact_after_healing"]
    assert engine._nodes[node.id].tier == MemoryTier.L1_WORKING


@pytest.mark.asyncio
async def test_v1_legacy_node_still_verifies(engine: MnemosEngineV2, secret: str) -> None:
    legacy = MemoryNode(content="Memória herdada da 3.0", importance=0.8,
                        tier=MemoryTier.L2_EPISODIC)
    legacy.hash_version = 1
    ledger = MerkleMemoryLedger(secret)
    legacy.content_hash = ledger.compute_node_hash(legacy, parent_hash=ledger.last_hash)
    ledger.register(legacy)
    engine._nodes[legacy.id] = legacy
    assert engine.ledger.verify_integrity(engine._nodes) is True


@pytest.mark.asyncio
async def test_v2_survives_restart(tmp_path: Path, secret: str) -> None:
    first = MnemosEngineV2(db_path=tmp_path / "memory.db", secret_key=secret)
    await first.remember("Lembrete persistente", importance=0.9)
    second = MnemosEngineV2(db_path=tmp_path / "memory.db", secret_key=secret)
    assert second.ledger.verify_integrity(second._nodes) is True
    assert list(second._nodes.values())[0].hash_version == 2


@pytest.mark.asyncio
async def test_schema_version_recorded(tmp_path: Path, secret: str) -> None:
    MnemosEngineV2(db_path=tmp_path / "memory.db", secret_key=secret)
    import sqlite3

    conn = sqlite3.connect(tmp_path / "memory.db")
    value = conn.execute(
        "SELECT value FROM mnemos_meta WHERE key='schema_version'").fetchone()[0]
    assert value == "4"
    conn.close()


@pytest.mark.asyncio
async def test_tier_filtered_recall(engine: MnemosEngineV2) -> None:
    await engine.remember("O servidor usa firewall nftables.", importance=0.9,
                          triplets=[("servidor", "usa_firewall", "nftables")])
    rows = await engine.recall_details("firewall do servidor", tiers=["L1_WORKING"])
    assert len(rows) == 1
    assert await engine.recall_details("firewall do servidor", tiers=["L3_SEMANTIC"]) == []


def test_cli_version() -> None:
    result = subprocess.run([sys.executable, "-m", "mnemos.cli", "--version"],
                            capture_output=True, text=True, cwd=Path(__file__).parents[1])
    assert result.returncode == 0
    assert result.stdout.strip() == f"Mnemos {__version__}"


@pytest.mark.parametrize("command", ["consolidate", "restore", "export"])
def test_cli_help_lists_new_commands(command: str) -> None:
    result = subprocess.run([sys.executable, "-m", "mnemos.cli", "--help"],
                            capture_output=True, text=True, cwd=Path(__file__).parents[1])
    assert command in result.stdout


def test_cli_restore_refuses_missing_backup(tmp_path: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "mnemos.cli", "restore", "--backup", str(tmp_path / "nope.db"),
         "--db", str(tmp_path / "memory.db")],
        capture_output=True, text=True, cwd=Path(__file__).parents[1])
    assert result.returncode != 0
    assert "backup não encontrado" in result.stdout


def test_cli_export_creates_json(tmp_path: Path, secret: str) -> None:
    engine = MnemosEngineV2(db_path=tmp_path / "memory.db", secret_key=secret)
    import asyncio

    asyncio.run(engine.remember("Lembrete exportável", importance=0.9))
    output = tmp_path / "export.json"
    env = dict(os.environ, MNEMOS_SECRET_KEY=secret)
    result = subprocess.run(
        [sys.executable, "-m", "mnemos.cli", "export", "--db", str(tmp_path / "memory.db"),
         "--output", str(output)],
        capture_output=True, text=True, env=env, cwd=Path(__file__).parents[1])
    assert result.returncode == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["version"] == 4 and len(payload["nodes"]) == 1


def test_api_conflicts_and_paths(engine: MnemosEngineV2) -> None:
    import asyncio

    asyncio.run(engine.remember("O servidor usa firewall nftables.", importance=0.9,
                                triplets=[("servidor", "usa_firewall", "nftables")]))
    asyncio.run(engine.remember("O servidor usa firewall ebpf_shield.", importance=0.9,
                                triplets=[("servidor", "usa_firewall", "ebpf_shield")]))
    handler = make_handler(engine)
    assert len(engine.graph.conflicts) == 1
    activation = engine.graph.spreading_activation(["servidor"], depth=1)
    assert "nftables" in activation or "ebpf_shield" in activation
    assert handler is not None


def test_api_token_required(monkeypatch: pytest.MonkeyPatch, engine: MnemosEngineV2) -> None:
    monkeypatch.setenv("MNEMOS_TOKEN", "segredo")
    handler_cls = make_handler(engine)
    instance = handler_cls.__new__(handler_cls)
    instance.headers = {"Authorization": "Bearer errado"}
    assert instance._token_missing() is True
    instance.headers = {"Authorization": "Bearer segredo"}
    assert instance._token_missing() is False
