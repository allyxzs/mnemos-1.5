<div align="center">
  <img src="assets/logo.svg" width="560" alt="Mnemos 1.5 Memory Studio">
  <p><strong>Lembre. Conecte. Entenda.</strong><br>Uma memória local para agentes, com busca explicável e painel visual.</p>
</div>

![Prévia ilustrativa do Mnemos Studio](assets/studio.svg)

# Mnemos 1.5 · Memory Studio

Esta edição transforma o motor do [Mnemos original](https://github.com/allyxzs/mnemos) em uma ferramenta de uso diário: armazena memórias em SQLite, recupera resultados com a contribuição de cada critério visível e oferece um painel local responsivo. **O repositório de origem apresenta o motor como v2.5; “1.5” é o nome desta edição separada, não uma afirmação de que o motor original era v1.4.** A API Python `MnemosEngineV2` foi mantida para compatibilidade.

> As prévias e GIFs usam dados fictícios e são ilustrações da interface. O painel e a API são implementados no projeto; as imagens não são capturas de uma sessão real.

## O que mudou nesta edição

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

A memória ativa é dividida em L1 de trabalho, L2 episódica e L3 semântica. O engine pode consolidar, fundir itens semelhantes e promover memórias muito acessadas. O ledger encadeia hashes e assinaturas HMAC do conteúdo; `audit` verifica e tenta restaurar o estado vivo a partir dos snapshots mantidos em memória.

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
mnemos list --db ./mnemos.db
mnemos audit
mnemos demo
mnemos benchmark
```

Sem `--db`, os comandos persistentes usam `~/.mnemos/memory.db`. `audit`, `demo` e `benchmark` são exemplos isolados em memória e não alteram esse banco. O JSON retornado por `recall` inclui `components` (`vector`, `bm25`, `retention`, `graph`) e `score`.

## API do Studio

| Método | Rota | Retorno |
| --- | --- | --- |
| `GET` | `/api/stats` | Total, camadas, arestas, raiz e integridade |
| `GET` | `/api/memories` | Memórias recentes |
| `GET` | `/api/graph` | Relações do grafo |
| `POST` | `/api/remember` | ID da memória criada |
| `POST` | `/api/recall` | Resultados e parcelas do score |
| `POST` | `/api/audit` | Relatório de integridade e reparo |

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
tests/                 suíte original e testes do Studio
assets/                logo, prévias e GIFs ilustrativos
```

```bash
ruff check src/ tests/
pytest -q
python -m mnemos.cli audit
```

## Limites atuais

O Studio foi pensado para **uso local e individual**: não oferece login, TLS nem isolamento multiusuário. A chave HMAC padrão do motor é demonstrativa; configure uma chave própria ao integrar `MnemosEngineV2` em outro sistema. A sanitização é heurística e não garante proteção completa contra textos maliciosos. O armazenamento SQLite não é criptografado. A restauração de estado vivo depende dos snapshots em memória e **não substitui um backup verificado do banco**. Não exponha o Studio diretamente à internet.

## Próximos passos

Importação/exportação com validação de integridade, autenticação, busca com filtros por camadas, snapshots duráveis e visualização interativa de caminhos do grafo.

<div align="center"><sub>Mnemos 1.5 · memória com contexto e rastros ◈</sub></div>
