![Mnemos 4.0 — Memory Studio](assets/logo.svg)

# Mnemos 4.0 · Memory Studio

> **Memória durável, assinada e explicável para agentes.** Ingestão protegida, recall quad-fusion, ledger Merkle+HMAC com auto-cura, e Studio local em uma única base Python.

![Mnemos 4.0 — visão do painel](assets/studio.svg)
![Mnemos 4.0 — prévia de busca](assets/recall.svg)

**Sem serviço externo:** tudo roda em SQLite local, sem chave de API e sem rede.

## Por que Mnemos 4.0

| Camada | O que faz |
| --- | --- |
| **L1 — Working** | Memórias frescas, de acesso imediato. |
| **L2 — Episodic** | Registros recentes que consolidam ou expiram. |
| **L3 — Semantic** | Conhecimento durável e relações entre entidades. |

- **Ledger assinado (hash v2):** cada nó recebe um hash HMAC que cobre conteúdo, camada, importância e o hash anterior; qualquer adulteração é detectada, e a auto-cura restaura o original a partir do backup do ledger.
- **Recall quad-fusion explicável:** vetor, BM25, retenção de Ebbinghaus e ativação do grafo, com cada componente exposto no resultado.
- **Sanitizador cognitivo:** bloqueia tentativas de injeção de prompt antes de gravar.
- **Consolidação dialética:** detecta conflitos entre relações e promove o conhecimento vencedor.
- **Snapshot SQLite + restore verificado:** backup completo, com verificação de integridade antes e depois da restauração.
- **Studio local com token opcional:** explore memórias, conflitos e caminhos do grafo no navegador.

## Começo rápido

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
mnemos --version      # Mnemos 4.0.0
mnemos demo
mnemos audit          # auditoria de integridade + auto-cura
mnemos benchmark
mnemos studio         # abre http://127.0.0.1:8765
```

O banco padrão fica em `~/.mnemos/memory.db`. Para usar outro caminho, passe `--db <caminho>`.

## Demonstração

![Captura de uma memória](assets/capture.gif)
![Recall com explicação dos quatro sinais](assets/recall.gif)

## Uso pela CLI

```bash
mnemos remember --text "O servidor usa firewall nftables." --importance 0.9
mnemos recall --query "Qual firewall protege o servidor?" --top 3
mnemos recall --query "Qual firewall protege o servidor?" --tier L2_EPISODIC
mnemos list
mnemos consolidate
mnemos export --output memoria.json
mnemos backup --output backup.db
mnemos restore --backup backup.db --db ~/.mnemos/memory.db --force
```

O `restore` verifica a integridade do backup **antes** de copiar e do banco restaurado **depois**; sem `--force`, ele recusa sobrescrever um banco existente.

## Studio local

```bash
mnemos studio --port 8765
# Autenticação opcional por token:
MNEMOS_TOKEN=segredo mnemos studio
```

- `GET /api/stats` — contagem por camada, integridade e raiz do ledger.
- `GET /api/memories?tier=L2_EPISODIC&limit=50` — memórias recentes, com filtro por camada.
- `POST /api/remember` — grava uma memória (opcional: `triplets`).
- `POST /api/recall` — busca explicável; aceita `tiers` para filtrar camadas.
- `GET /api/graph` — arestas do grafo semântico.
- `GET /api/graph/paths?entity=servidor&depth=2` — ativação espalhada a partir de uma entidade.
- `GET /api/conflicts` — conflitos dialéticos detectados.
- `POST /api/audit` — verificação de integridade com auto-cura.

Com `MNEMOS_TOKEN` definido, as rotas `/api/*` exigem `Authorization: Bearer <token>`; os arquivos estáticos do painel continuam públicos. O token digitado no painel é guardado apenas na sessão do navegador.

## Como funciona

1. **Ingestão:** o conteúdo passa pelo sanitizador; nós de alta importância vão para L1 e triplas alimentam o grafo.
2. **Assinatura:** cada memória é registrada no ledger com hash HMAC v2, encadeado ao anterior.
3. **Recall:** o motor combina vetor, BM25, retenção e grafo em um score único e retorna cada componente.
4. **Consolidação:** memórias pouco acessadas expiram, conflitos são resolvidos e o conhecimento vencedor é promovido a L3.
5. **Auto-cura:** a auditoria detecta qualquer divergência de hash e restaura o conteúdo original.

## Verificação

```bash
pytest -q
ruff check .
mnemos audit
```

## Atualização 3.0

A 3.0 introduziu o ledger durável em SQLite (WAL), a consolidação dialética e o Studio web local. A 4.0 mantém compatibilidade total com bancos da 3.0: ao abrir um banco antigo, os nós existentes seguem com `hash_version=1` e continuam verificando; apenas memórias novas passam a usar o hash v2.

## Licença

MIT — veja [LICENSE](LICENSE).
