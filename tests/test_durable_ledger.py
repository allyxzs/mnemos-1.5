import sqlite3

import pytest

from mnemos.core.engine import MnemosEngineV2


@pytest.mark.asyncio
async def test_tampered_memory_is_detected_and_restored_after_restart(tmp_path):
    db = tmp_path / "memory.db"
    engine = MnemosEngineV2(db_path=db, secret_key="private-test-key")
    first = await engine.remember("Servidor usa nftables.")
    await engine.remember("Banco usa SQLite WAL.")
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE memory_nodes SET content='texto alterado' WHERE id=?", (first.id,))
    restarted = MnemosEngineV2(db_path=db, secret_key="private-test-key")
    assert not restarted.ledger.verify_integrity(restarted._nodes)
    report = await restarted.verify_and_heal()
    assert report["healed_nodes_count"] == 1
    assert report["intact_after_healing"]
    assert MnemosEngineV2(db_path=db, secret_key="private-test-key")._nodes[first.id].content == first.content


@pytest.mark.asyncio
async def test_tampered_ledger_is_not_used_for_healing(tmp_path):
    db = tmp_path / "memory.db"
    engine = MnemosEngineV2(db_path=db, secret_key="private-test-key")
    await engine.remember("Memória original")
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE ledger_entries SET snapshot_json=replace(snapshot_json, 'original', 'adulterada')")
    restarted = MnemosEngineV2(db_path=db, secret_key="private-test-key")
    report = await restarted.verify_and_heal()
    assert not report["intact_after_healing"]
    assert report["healed_nodes_count"] == 0
    with pytest.raises(RuntimeError, match="integrity"):
        await restarted.remember("Outra memória")


@pytest.mark.asyncio
async def test_legacy_database_is_migrated_once(tmp_path):
    db = tmp_path / "memory.db"
    engine = MnemosEngineV2(db_path=db)
    await engine.remember("Memória antiga")
    with sqlite3.connect(db) as conn:
        conn.execute("DELETE FROM ledger_entries")
    migrated = MnemosEngineV2(db_path=db)
    assert migrated.ledger.verify_integrity(migrated._nodes)
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM ledger_entries").fetchone()[0] == 1


@pytest.mark.asyncio
async def test_sqlite_backup_keeps_ledger_and_rejects_overwrite(tmp_path):
    db = tmp_path / "memory.db"
    engine = MnemosEngineV2(db_path=db)
    await engine.remember("Backup consistente em WAL")
    target = tmp_path / "backup.db"
    engine.store.backup_to(target)
    restored = MnemosEngineV2(db_path=target)
    assert len(restored._nodes) == 1
    assert restored.ledger.verify_integrity(restored._nodes)
    with pytest.raises(FileExistsError):
        engine.store.backup_to(target)
