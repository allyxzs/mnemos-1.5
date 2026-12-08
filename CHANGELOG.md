# Changelog — Mnemos

Todas as mudanças relevantes do projeto, em ordem cronológica inversa.

## 4.0.0 — 2026-12-08

### Segurança e integridade

- **Hash v2 do ledger:** o `content_hash` passa a assinar também a camada (`tier`) e a importância (`importance`, arredondada a 4 casas). Adulterar qualquer um desses campos no SQLite agora é detectado na verificação de integridade e restaurado pela auto-cura, que também restaura `tier` e `importance` do snapshot assinado.
- **Compatibilidade com bancos antigos:** nós com `hash_version=1` continuam verificando com o payload legado; entradas novas usam `hash_version=2`. A coluna `hash_version` é criada por migração automática em bancos existentes.
- **Reassinatura de transições legítimas:** evicção L1 → L2, promoção para L3 e fusão na consolidação alteram campos assinados pelo hash v2; o ledger reassina a cadeia a partir da entrada alterada, mantendo o encadeamento de `parent_hash` e as assinaturas HMAC.
- **Autenticação opcional por token no Studio:** com `MNEMOS_TOKEN` definida, todas as rotas `/api/*` exigem `Authorization: Bearer <token>` (401 sem ele). Os arquivos estáticos continuam públicos.
- **Endurecimento do Studio:** `Content-Length` inválido em `POST` responde 400 em vez de derrubar a conexão.

### CLI

- Novo comando `consolidate`: roda a consolidação e imprime o relatório em JSON.
- Novo comando `restore --backup ARQUIVO --db ALVO [--force]`: restauração assistida com verificação de integridade do backup antes e depois da cópia.
- Novo comando `export --db --output ARQUIVO`: despeja `{"version": 4, "exported_at", "nodes", "edges"}` em JSON.
- Flag `--version`: imprime a versão e sai.
- `recall` ganha `--tier` (valores separados por vírgula) para filtrar por camada.

### Studio e API

- `GET /api/conflicts`: lista de conflitos dialéticos do grafo.
- `GET /api/graph/paths?entity=X&depth=2`: ativação por propagação a partir de uma entidade (profundidade 1–3).
- `GET /api/memories?tier=...&limit=...`: filtro por camada e limite (padrão 50, máximo 200).
- `POST /api/recall` aceita `tiers` opcional.
- `/api/stats` passa a incluir `conflicts`.
- Painel: campo de token no cabeçalho (salvo em `sessionStorage`), filtro por camada nas memórias e no recall, seção de conflitos e explorador de caminhos do grafo.

### Armazenamento

- Nova tabela `mnemos_meta` com `schema_version=4`.
- Índice em `memory_nodes(created_at)`.

### Outros

- Licença MIT (`LICENSE`) e este `CHANGELOG.md`.
- CI com matriz de Python 3.11 e 3.12.
- Versão 4.0.0 em todo o projeto (código, CLI, Studio, GIFs, SVGs e README).

## 3.0.0 — 2026-12-07

- **Ledger durável:** cada entrada assinada é salva em `ledger_entries` numa transação SQLite junto com o estado vivo; após reiniciar, o motor usa os snapshots persistidos para detectar texto alterado e restaurar o conteúdo original.
- **Backup SQLite:** `mnemos backup` usa a API de backup do SQLite, inclui o WAL e o ledger, e exige um arquivo novo.
- **Studio:** painel web local com captura de memórias, busca explicável, camadas L1/L2/L3 e grafo semântico, servido em `127.0.0.1:8765`.
- **Busca explicável:** cada resultado mostra o score e as parcelas de vetor, BM25, retenção e grafo.
- **Migração automática de banco 1.5:** quando a tabela de ledger está vazia, a primeira abertura cria um ponto inicial a partir dos registros existentes.
- **Chave configurável:** `MNEMOS_SECRET_KEY` lida pelo CLI e pelo Studio.
