# Changelog

## 4.0.0 — 2026-12-08

- Hash v2 do ledger assina camada e importância; tamper nesses campos agora é detectado e curado.
- `MerkleMemoryLedger.resign()` reassina a cadeia nas transições legítimas (evicção L1→L2, promoção a L3, fusão).
- CLI: `consolidate`, `restore --backup/--db [--force]`, `export --db/--output`, `--version` e `recall --tier`.
- Studio/API: `GET /api/conflicts`, `GET /api/graph/paths?entity&depth=1..3`, `GET /api/memories?tier&limit`, `tiers` em `POST /api/recall`, `conflicts` em `/api/stats`.
- Autenticação opcional por token no Studio (`MNEMOS_TOKEN`, `Authorization: Bearer`).
- Painel com campo de token, filtros por camada, seção de conflitos e explorador de caminhos do grafo.
- Armazenamento: tabela `mnemos_meta` (`schema_version=4`) e índice em `memory_nodes(created_at)`.
- CI com Python 3.11 e 3.12.
- Versão 4.0.0 em todo o projeto (código, CLI, Studio, SVGs e README).
- Compatibilidade: bancos da 3.0 abrem intactos; nós antigos ficam `hash_version=1`.

## 3.0.0 — 2026-12-08

- Ledger Merkle+HMAC durável em SQLite (WAL) com backup e restauração.
- Recall quad-fusion explicável (vetor + BM25 + retenção + grafo).
- Camadas L1/L2/L3 com consolidação dialética e resolução de conflitos.
- Sanitizador anti-poisoning.
- Studio web local em 127.0.0.1:8765.
