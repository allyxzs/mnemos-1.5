<div align="center">
  <img src="assets/logo.svg" width="560" alt="Mnemos 4.0 Memory Studio">
  <p><strong>Lembre. Conecte. Entenda.</strong><br>Uma memória local para agentes, com busca explicável e painel visual.</p>
</div>

![Prévia ilustrativa do Mnemos Studio](assets/studio.svg)

# Mnemos 4.0 · Memory Studio

Esta edição transforma o motor do [Mnemos original](https://github.com/allyxzs/mnemos) em uma ferramenta de uso diário: armazena memórias em SQLite, recupera resultados com a contribuição de cada critério visível e oferece um painel local responsivo. **O repositório de origem apresenta o motor como v2.5; esta linha de produto nasceu como 1.5, passou por 3.0 e agora evolui para 4.0, mantendo a API Python `MnemosEngineV2`.** 

> As prévias e GIFs usam dados fictícios e são ilustrações da interface. O painel e a API são implementados no projeto; as imagens não são capturas de uma sessão real.

## Atualização 4.0 · hash v2, restauração e Studio com token

A v4.0 endurece o ledger, completa o ciclo de vida do backup e abre o grafo no Studio — sem quebrar a API Python nem os bancos existentes.

- **Hash v2 do ledger:** o `content_hash` passa a assinar também a camada (`tier`) e a importância (`importance`). Adulterar esses campos no SQLite é detectado na verificação e restaurado pela auto-cura. Nós antigos (`hash_version=1`) continuam verificando com o payload legado; entradas novas usam `hash_version=2`, persistido no banco com migração automática.
- **Restauração assistida:** `mnemos restore --backup ARQUIVO --db ALVO [--force]` verifica a integridade do backup antes de copiar e do banco restaurado depois; recusa alvo existente sem `--force` e backup corrompido.
- **Exportação:** `mnemos export --db --output ARQUIVO` despeja `{"version": 4, "exported_at", "nodes", "edges"}` em JSON e recusa sobrescrever um arquivo existente.
- **Consolidação no CLI:** `mnemos consolidate` roda a consolidação e imprime o relatório em JSON.
- **Studio com token:** com `MNEMOS_TOKEN` definida, todas as rotas `/api/*` exigem `Authorization: Bearer <token>`; o painel tem campo de token no cabeçalho (salvo em `sessionStorage`). Sem token, a API continua aberta como antes.
- **Grafo no Studio:** `GET /api/conflicts` lista conflitos dialéticos, `GET /api/graph/paths?entity=X&depth=2` mostra a ativação por propagação (profundidade 1–3), e o painel ganhou seção de conflitos e explorador de caminhos.
- **Filtros por camada:** `mnemos recall --tier L1_WORKING,L2_EPISODIC`, `POST /api/recall` com `tiers` e `GET /api/memories?tier=...&limit=...` (padrão 50, máximo 200).
- **Armazenamento:** tabela `mnemos_meta` com `schema_version=4` e índice em `memory_nodes(created_at)`.
- **Licença e histórico:** `LICENSE` (MIT) e `CHANGELOG.md` com as entradas de 3.0 e 4.0.

## Atualização 3.0 · ledger que atravessa reinícios

A v1.5 reconstruía o ledger a partir da tabela de memórias ao abrir o banco. Na v3.0, cada entrada assinada é salva em `ledger_entries` numa transação SQLite junto com o estado vivo. Após reiniciar, o motor usa esses snapshots persistidos para detectar texto alterado na tabela `memory_nodes` e restaurar o conteúdo original. Se o próprio ledger ou a chave não forem válidos, **o motor bloqueia novas escritas, buscas e consolidação** em vez de tentar uma reparação insegura.

- **Migração automática de banco 1.5:** quando a tabela de ledger está vazia, a primeira abertura cria um ponto inicial a partir dos registros existentes. Essa migração confia nos dados presentes naquele momento; confira um backup anterior se suspeitar de adulteração prévia.
- **Backup consistente:** `mnemos backup` usa a API de backup do SQLite, inclui o WAL e o ledger e exige um arquivo novo para evitar substituição acidental.
- **Chave configurável:** `MNEMOS_SECRET_KEY` é lida pelo CLI e pelo Studio. Use a **mesma chave** em todas as aberturas do banco. Alterá-la sem migrar os dados invalida as assinaturas.
- **Observabilidade:** o Studio mostra quantos registros assinados existem e alerta se a cadeia não for íntegra.

## O que o Memory Studio oferece

| Área | Implementação |
| --- | --- |
| **Memory Studio** | Painel local para capturar, buscar e visualizar memórias, camadas L1/L2/L3 e relações semânticas. |
| **Busca explicável** | Cada resultado mostra o score e as parcelas de vetor determinístico, BM25, retenção e grafo. |
| **Uso persistente** | Novos comandos `remember`, `recall`, `list` e `studio` compartilham um banco SQLite WAL. Leituras atualizam contadores e persistem a mudança. |
| **API local** | Rotas JSON para memórias, grafo, estatísticas, busca e auditoria. Vinculada a `127.0.0.1`. |
| **Compatibilidade** | `demo`, `audit`, `benchmark`, grafo, sanitizador e motor Python do projeto original continuam disponíveis. |
| **Verificação** | Testes da busca explicável, persistência, API local e suíte original; lint e auditoria na CI. |

![Prévia ilustrativa da explicação de resultados](assets/recall.svg)

### Veja o fluxo

![GIF ilustrativo da captura de memória](assets/capture.gif)

![GIF ilustrativo da busca explicável](assets/recall.gif)

## Como funciona

```mermaid
flowchart LR
    A[CLI ou painel local] --> B[Motor Mnemos]
    B --> C[Memórias L1 L2 L3]
    B --> D[Grafo semântico]
    C --> E[SQLite WAL]
    D --> E
    B --> F[Score explicado]
```

`remember` valida o texto, calcula um vetor local e registra a memória no ledger. Triplas opcionais criam relações no grafo. `recall` combina quatro parcelas ponderadas: cosseno `0,40`, BM25 `0,20`, retenção `0,20` e ativação do grafo `0,20` por padrão. O painel mostra cada parcela *já ponderada*. O vetor usa n-gramas determinísticos e **não depende de API externa ou modelo de embeddings**. Sem entidades semente, a contribuição do grafo na busca do painel é zero; a API Python aceita `seed_entities`.

A memória ativa é dividida em L1 de trabalho, L2 episódica e L3 semântica. O engine pode consolidar, fundir itens semelhantes e promover memórias muito acessadas. O ledger encadeia hashes e assinaturas HMAC do conteúdo; os snapshots assinados também são persistidos no banco. A auditoria compara o estado vivo com a cadeia e restaura alterações de conteúdo quando o ledger é válido. Na v4.0, o hash v2 também cobre camada e importância, então alterações nesses campos são detectadas e restauradas do mesmo jeito.

## Instalação

Requer Python **3.10+**.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

No Windows, ative com `.venv\Scripts\activate`. As dependências de execução são Python e Pydantic; o painel usa apenas a biblioteca padrão do Python.

## Comece pelo painel

```bash
mnemos studio --db ./mnemos.db --port 8765
```

Abra **http://127.0.0.1:8765**. Digite uma memória, ajuste a importância e, se desejar, inclua relações no formato `sujeito | relação | objeto`, uma por linha. Busque por palavras e veja como as parcelas do score contribuíram. O botão de integridade executa a verificação do ledger. O servidor escuta somente no computador local; outros dispositivos não acessam esse endereço por padrão.

## CLI persistente

```bash
mnemos remember --db ./mnemos.db --text "O servidor usa firewall nftables." --importance 0.9
mnemos recall --db ./mnemos.db --query "Qual firewall do servidor?" --top 3
mnemos recall --db ./mnemos.db --query "Qual firewall do servidor?" --tier L1_WORKING,L2_EPISODIC
mnemos list --db ./mnemos.db
mnemos backup --db ./mnemos.db --output ./mnemos-backup.db
mnemos restore --backup ./mnemos-backup.db --db ./mnemos-restaurado.db
mnemos export --db ./mnemos.db --output ./mnemos-export.json
mnemos consolidate --db ./mnemos.db
mnemos --version
mnemos audit
mnemos demo
mnemos benchmark
```

Para usar uma chave própria, defina `MNEMOS_SECRET_KEY` antes de executar os comandos ou o Studio. Guarde-a fora do repositório e do backup. **Não mude a chave de um banco existente sem planejar a migração.** Para restaurar um backup, pare o Studio, preserve o banco atual em outro lugar e use uma cópia do arquivo de backup como `--db` com a mesma chave.

Sem `--db`, os comandos persistentes usam `~/.mnemos/memory.db`. `audit`, `demo` e `benchmark` são exemplos isolados em memória e não alteram esse banco. O JSON retornado por `recall` inclui `components` (`vector`, `bm25`, `retention`, `graph`) e `score`.

## API do Studio

| Método | Rota | Retorno |
| --- | --- | --- |
| `GET` | `/api/stats` | Total, camadas, arestas, entradas assinadas, raiz e integridade |
| `GET` | `/api/memories?tier=...&limit=...` | Memórias recentes, com filtro por camada e limite (padrão 50, máx. 200) |
| `GET` | `/api/graph` | Relações do grafo |
| `GET` | `/api/graph/paths?entity=X&depth=2` | Ativação por propagação a partir de uma entidade (profundidade 1–3) |
| `GET` | `/api/conflicts` | Conflitos dialéticos do grafo |
| `POST` | `/api/remember` | ID da memória criada |
| `POST` | `/api/recall` | Resultados e parcelas do score (aceita `tiers` opcional) |
| `POST` | `/api/audit` | Relatório de integridade e reparo |

Com `MNEMOS_TOKEN` definida, todas as rotas `/api/*` exigem o cabeçalho `Authorization: Bearer <token>` e respondem `401 {"error": "token necessário"}` sem ele. Os arquivos estáticos (`/`, `/app.css`, `/app.js`) continuam públicos.

```bash
curl -X POST http://127.0.0.1:8765/api/remember \
  -H 'Content-Type: application/json' \
  -d '{"content":"O servidor usa firewall nftables.","importance":0.9,"triplets":[["servidor","usa_firewall","nftables"]]}'

curl -X POST http://127.0.0.1:8765/api/recall \
  -H 'Content-Type: application/json' \
  -d '{"query":"firewall do servidor","top_k":3}'
```

A API aceita até 32 KiB de JSON por solicitação; cada memória tem até 4.000 caracteres, cada busca até 500 e cada captura até 20 triplas. O painel insere conteúdo com `textContent`, sem interpretar HTML das memórias.

## Estrutura e verificação

```text
src/mnemos/core/       memória, modelos e ledger
src/mnemos/memory/     grafo semântico
src/mnemos/storage/    SQLite WAL
src/mnemos/security/   sanitização heurística
src/mnemos/studio.py   servidor HTTP local
src/mnemos/web/        painel responsivo
src/mnemos/cli.py      comandos de uso e demonstração
tests/                 suíte original, testes do Studio e testes da 4.0
assets/                logo, prévias e GIFs ilustrativos
LICENSE                licença MIT
CHANGELOG.md           histórico de versões
```

```bash
ruff check src/ tests/
pytest -q
python -m mnemos.cli audit
```

## Limites atuais

O Studio foi pensado para **uso local e individual**: não oferece TLS nem isolamento multiusuário. A autenticação opcional por token (`MNEMOS_TOKEN`) protege as rotas `/api/*` com um segredo compartilhado, mas não substitui login por usuário. A chave HMAC padrão do motor é demonstrativa; configure uma chave própria ao integrar `MnemosEngineV2` em outro sistema. A sanitização é heurística e não garante proteção completa contra textos maliciosos. O armazenamento SQLite não é criptografado. O ledger persistido ajuda a detectar alterações no conteúdo, mas não impede que um atacante com acesso ao arquivo e à chave reescreva o banco. A validação não cobre exclusões legítimas versus maliciosas de nós podados. Guarde backups fora do dispositivo. Não exponha o Studio diretamente à internet.

## Próximos passos

Exportação com importação correspondente, expiração configurável de memórias L2, visualização interativa do grafo no painel e empacotamento do Studio como aplicativo instalável.

<div align="center"><sub>Mnemos 4.0 · memória com contexto e rastros ◈</sub></div>
