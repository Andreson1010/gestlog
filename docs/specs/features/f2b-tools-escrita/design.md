# F2b — Tools de escrita HITL (AD-010) — Design

**Spec**: `docs/specs/features/f2b-tools-escrita/spec.md`
**Status**: Awaiting human approval

---

## Architecture Overview

A F2b **estende** a infra HITL da F2 (`correcoes/`) com um novo caminho de entrada:
as **tools de ação do AD-010** passam a ser vinculadas ao grafo do copiloto web,
mas com um executor interceptado. No loop ReAct (`src/gestlog/agents/base.py`),
uma chamada a tool de ação **não executa o corpo da tool** — ela invoca o serviço
de captura, que valida alvo/parâmetros dentro da empresa, aplica idempotência e
materializa um `ItemCorrecao` com `origem="copiloto"`. A decisão (fila
`/correcoes`) e os guardas são os da F2; a **aplicação** de itens de copiloto
despacha para o executor declarado da ferramenta (semântica por tool — decisão 2)
em vez do upsert de campo único.

AD-002 continua garantido por construção: o LLM pode **chamar** a tool (ela precisa
estar vinculada para o modelo conhecê-la), mas o único efeito possível no loop é a
**proposta** — a escrita vive em `correcoes/`, atrás da decisão humana, exatamente
como na F2 (a inversão: na F2 a escrita nunca chegou ao grafo; na F2b o grafo só
gera proposta).

```mermaid
graph TD
    Op[Operador] -->|chat /chat/stream| Cop[CopilotService]
    Cop -->|build_graph specialist_tools| Grafo[grafo ReAct supervisor+especialistas]
    Grafo -->|tool call de AÇÃO| Cap[Interceptação no loop agents/base.py]
    Cap -->|registra proposta| SvcA[Serviço de captura correcoes/]
    SvcA -->|valida alvo + dedup| Repo[(CorrectionRepository)]
    SvcA -->|ItemCorrecao origem=copiloto pendente| DB[(Postgres: item_correcao)]
    SvcA -->|evento proposta| Audit[registrar_evento · catálogo fechado]
    Cap -->|ToolMessage: proposta aguarda decisão| Grafo
    Aprov[Aprovador admin/gestor] -->|/correcoes| Web[FastAPI web/correcoes.py]
    Web -->|exigir_papel| Svc[CorrectionService · aprovar/rejeitar]
    Svc -->|item copiloto| Exec[Executor por semântica da tool]
    Exec -->|upsert tenant-scoped| Cat[Stock/Supplier/Transport upsert]
    Exec -->|aplicada/falhou evento| Audit
    Cat --> DB
```

**Fronteira `apps → agents → libs` preservada:** a captura mora em `correcoes/`
(camada libs/domínio), os mecanismos de interceptação em `agents/` (chamam
`correcoes` via função injetada — sem import invertido), as rotas em `web/`.
`docs/` nunca é importado.

---

## Code Reuse Analysis

### Existing Components to Leverage

| Component | Location | How to Use |
| --- | --- | --- |
| `ItemCorrecao` + máquina de estados | `db/models.py` | Estendida com `origem`/`ferramenta`/`parametros`; estados terminais e guardas reusados |
| `CorrectionService.aprovar/rejeitar` | `correcoes/servico.py` | Caminho de decisão reusado; `_aplicar` ganha despacho por origem da item |
| `CorrectionRepository` (dedup/trilha/purga) | `repositories/correcoes.py` | Novo método de busca de pendente equivalente por ferramenta/alvo/parâmetros |
| Fila `/correcoes` + guardas | `web/correcoes.py` (`exigir_papel(*PAPEIS_APROVADORES)`, PRG 303, 404/409/422) | Reusados ipsis litteris; templates estendidos |
| `registrar_evento` + catálogo `EVENTOS` | `audit/eventos.py` | 5 eventos semânticos novos no mesmo catálogo fechado |
| Retenção | `audit/retencao.py` + `purgar_expiradas` | Nada a mudar: purga por status terminal já cobre itens de ação |
| `upsert` dos catálogos | `repositories/catalog.py` | Efeito das tools de classe "mutação de dado", tenant-scoped |
| Anti-concurrent-write | padrão `valor_no_pedido` da F2 | Generalizado para snapshot de campos-alvo da ação |
| Concorrência de decisão | checagem de estado lido + `UPDATE ... WHERE status='pendente'` | Reusada (E4) |
| Tools tenant-scoped por closure | `build_inventory_tools(repo, empresa_id)` etc. | Padrão replicado nas fábricas de tools de ação (incluem `user_id` para autoria) |
| `get_sync_session` | `web/ingestion_ui.py` | Dívida: movida para `web/deps.py` (F2B-27) |
| Testes | `tests/conftest.py` (`fake_model_cls`), suíte F2 | Mesmos padrões; contrato read-only atualizado (F2B-25) |

### Integration Points

| System | Integration Method |
| --- | --- |
| Grafo (`build_graph`) | `specialist_tools` já injetável — `CopilotService.tools_por_dominio()` passa a incluir as tools de ação |
| Banco | Alembic: nova revision (colunas de `item_correcao`) |
| Auditoria | `registrar_evento` nos caminhos captura/decisão/execução/falha (caller é a UoW) |
| Chat SSE | Nenhuma mudança de forma; o texto de proposta flui na resposta do especialista |

---

## Components

### 1. Registro declarativo de materialização (`src/gestlog/correcoes/materiaizacao.py`)

- **Purpose**: fonte única da decisão 2 — declara, por ferramenta, a classe de
  efeito e o roteiro de execução.
- **Interfaces**:
  - `ClasseEfeito` — `Literal["mutacao", "evento_operacional", "so_trilha"]`
  - `@dataclass(frozen=True) DeclaracaoTool: ferramenta, dominio, classe, campos_alvo, executor` — `campos_alvo` são os campos do modelo que a mutação pode tocar (validação de parâmetros) e base do snapshot de conflito; `executor` é o roteiro de aplicação (quais upserts/eventos)
  - `declaracao(ferramenta: str) -> DeclaracaoTool` ( KeyError → ferramenta fora do catálogo)
  - `CATALOGO_ACAO: tuple[DeclaracaoTool, ...]` — as 9 tools
- **Dependencies**: nada (dados declarativos).
- **Reuses**: padrão declarativo dos dicts `_FONTES_CADASTRO`/`_CAMPOS_UPSERT` da F2.

### 2. Serviço de captura (`src/gestlog/correcoes/captura.py`)

- **Purpose**: transformar a chamada do especialista em proposta pendente — sem
  efeito, com idempotência e validação tenant-scoped.
- **Location**: `correcoes/` (camada libs/domínio; espelha `CorrectionService`).
- **Interfaces**:
  - `@dataclass(frozen=True) class CapturaService: session, empresa_id, user_id`
  - `registrar_proposta(ferramenta: str, parametros: Mapping) -> ResultadoCaptura` — `ResultadoCaptura = (item: ItemCorrecao, duplicata: bool)`:
    1. Resolve a declaração; ferramenta fora do catálogo → `FerramentaDesconhecida` (não vaza nada).
    2. Valida `parametros` contra `campos_alvo` + resolve o alvo **pelo
       `empresa_id` da sessão**; alvo inexistente ou de outra empresa →
       `AlvoCapturaInvalido` (404-agnostico; sem vazar existência) — E2/F2B-20.
    3. **Dedup idempotente (decisão 5):** existe pendente equivalente (mesma
       empresa + mesma ferramenta + mesmo alvo + parâmetros canônicos idênticos)
       → **descarta** a nova chamada e devolve o item existente com
       `duplicata=True`; não atualiza, não empilha (F2B-06).
    4. Cria `ItemCorrecao(origem="copiloto", ferramenta=..., parametros=...,
       alvo_chave=..., campo="<ação>", valor_no_pedido=snapshot, justificativa=...,
       status="pendente")` e o evento de proposta no catálogo (F2B-15) — **sem
       commit**: o commit fica com a UoW do turno do chat (proposta nunca órfã).
- **Snapshot de conflito (C4/E3):** `valor_no_pedido` guarda a serialização
  canônica dos `campos_alvo` do alvo no momento da captura (mesma serialização da
  F2); a comparação na aprovação reusa o padrão de `MOTIVO_CONFLITO`.
- **Justificativa:** derivada do turno (texto da resposta do especialista), texto
  livre fica no item — nunca no `detalhe` do evento.
- **Reuses**: serialização canônica de valores da F2 (`correcoes/completude.py`).

### 3. Interceptação no loop ReAct (`src/gestlog/agents/base.py`)

- **Purpose**: garantir AD-002 no ponto onde o loop executa tools.
- **Interfaces**:
  - Marcador de ação: tools de ação são envolvidas por um wrapper (subclasse de
    `BaseTool` ou atributo de classe) que carrega a declaração + o serviço de
    captura injetado; wrapper é o único tipo reconhecido como "de ação".
  - `_ferramentas_intermediarias` (linha ~96): para chamada a tool de ação →
    `registrar_proposta(...)`; a `ToolMessage` devolvida ao modelo é o **feedback
    fixo** (decisão 7): *"Ação proposta e registrada; aguarda decisão humana na
    fila de correções."* (variações: duplicata descartada → mesma mensagem
    referenciando que já aguarda decisão; captura recusada → mensagem neutra sem
    vazar existência). O nome da tool soma em `tools_consultadas`.
  - Caminho terminal (linha ~153): inalterado — só dispara para a tool comum
    `enviar_resposta_logistica` com **um único** tool call; tool de ação em lote
    ou isolada sempre passa pelo caminho intermediário (teste de contrato cobre os
    dois caminhos nos três especialistas).
- **Dependência injetada**: o nó não conhece `correcoes` por import direto — o
  wrapper carrega a callable de captura construída pelo `CopilotService`
  (fronteira `agents` preservada; em testes injeta-se captura fake).
- **Reuses**: estrutura atual de `create_specialist_node` (limite de passos,
  `tools_consultadas`, tokens).

### 4. Fábricas de tools de ação (`src/gestlog/tools/{inventory,transport,suppliers}.py`)

- **Purpose**: as 9 tools do catálogo, amarradas ao tenant e marcadas como ação.
- **Interfaces** (nomes canônicos das tools são os do AD-010; nomes das fábricas
  são livres):
  - estoque: `gerenciar_inventario`, `gerenciar_qualidade`, `escalar_operacoes`
  - transporte: `organizar_envio`, `coordenar_operacoes`,
    `gerenciar_manuseio_especial`, `processar_devolucoes`, `gerenciar_disrupcoes`
  - fornecedores: a **nova** face de ação de `tratar_conformidade` —
    `regularizar_fornecedor` (nome proposto); a checagem read-only
    `tratar_conformidade` **permanece** no conjunto de leitura.
- **Assinaturas**: parâmetros orientados ao negócio (ex.: `gerenciar_inventario
  (sku, quantidade, minimo, local)`), validados na captura; a tool nunca executa
  efeito — o corpo só existe para satisfazer o contrato `@tool` do LangChain e
  **não é alcançável** no loop (interceptado antes).
- **REPL (decisão 6)**: nenhum mock de tool de ação entra nos `TOOLS` dos módulos;
  os mocks existentes continuam exclusivos do `cli.py` (contrato read-only do
  REPL testado — F2B-26).

### 5. Extensão do modelo (`src/gestlog/db/models.py` + Alembic)

```python
class ItemCorrecao(Base):
    # colunas novas (nullable — itens de completude da F2 não mudam):
    origem: Mapped[str] = mapped_column(String(12), default="completude")
    ferramenta: Mapped[str | None] = mapped_column(String(60), nullable=True)
    parametros: Mapped[dict | None] = mapped_column(JSON, nullable=True)
```

- `campo` de itens de copiloto é a chave natural da ação (ex.: `acao`), mantendo os
  índices existentes funcionais; índice de dedup `(empresa_id, ferramenta,
  alvo_chave, status)` avaliado na migração.
- Máquina de estados, `decidido_por/papel_aprovador/decidido_em/aplicado_em/
  motivo_falha/motivo_rejeicao` — inalterados (reuso puro).
- Migração: 1 asserção por coluna em `upgrade` **e** `downgrade`; revisão vazia
  gerada pelo alembic nasce sem `sa`/`op` — reimportar antes de preencher.

### 6. Executor de ações (`src/gestlog/correcoes/servico.py` — extensão)

- **Purpose**: aplicar a ação aprovada conforme a declaração da ferramenta.
- **Interfaces**:
  - `aprovar(item_id, user_id, papel)` reusado; para `item.origem == "copiloto"`:
    1. Guardas da F2 (404/409 terminal) — inalterados (B5/B6).
    2. Resolve alvo pela chave natural no `empresa_id` da sessão; ausente →
       `falhou` (`motivo_falha="registro alvo inexistente"`) + evento de falha +
       409 sem escrita (E6/F2B-21).
    3. **Conflito:** recomputa o snapshot dos `campos_alvo`; divergente do
       `valor_no_pedido` → `falhou` ("registro alterado após a captura") + evento
       + 409 sem sobrescrever (C4/E3).
    4. **Sem no-op cego:** parâmetros idênticos ao estado atual → marca `aplicado`
       sem escrita efetiva (padrão EDG-05 da F2).
    5. **Execução pela declaração (F2B-03):** classe `mutacao` → sobrepõe os campos
       declarados e chama o `upsert` do tipo; classe `evento_operacional` →
       registra o evento operacional no catálogo fechado; classe `so_trilha` →
       nenhum efeito além da trilha. Tudo **depois** da decisão registrada
       (`decidido_por/papel_aprovador/decidido_em`) e na **mesma transação**
       (B2/C1).
    6. `aplicado_em` + eventos de aprovação/aplicação; commit (C5 sai da fila).
  - Falha na execução → `session.rollback()` e, em transação nova, `falhou` +
    evento de falha (padrão `_falhar_apos_erro` da F2) (C3/E5).
- **Fronteira F2c:** nenhuma declaração inclui efeito externo (e-mail/API).

### 7. Eventos de auditoria (`src/gestlog/audit/eventos.py`)

Nomes de constantes propostos (livres — story out of scope; valores únicos no
catálogo fechado):

| Constante (proposta) | Valor (proposta) | Call site | `detalhe` |
| --- | --- | --- | --- |
| `EVENTO_ACAO_PROPOSTA` | `acao_proposta` | captura | `{item_id, ferramenta, tipo, alvo_chave}` |
| `EVENTO_ACAO_APROVADA` | `acao_aprovada` | `aprovar` (item copiloto) | `{item_id, ferramenta, tipo, alvo_chave}` |
| `EVENTO_ACAO_REJEITADA` | `acao_rejeitada` | `rejeitar` (item copiloto) | `{item_id, ferramenta, tipo, alvo_chave}` |
| `EVENTO_ACAO_APLICADA` | `acao_aplicada` | `aprovar` (após execução) | `{item_id, ferramenta, tipo, alvo_chave, aprovador}` |
| `EVENTO_ACAO_FALHOU` | `acao_falhou` | `aprovar` (conflito/alvo/erro) | `{item_id, motivo (código)}` |

`detalhe` **nunca** carrega `parametros` completos, justificativa, motivo de
rejeição (texto livre) nem PII — parâmetros completos ficam no item, referenciáveis
por `item_id` (C6/F2B-15; mesma regra da F2). Os eventos `correcao_*` da F2 e os
eventos do chat permanecem inalterados.

### 8. Web (`src/gestlog/web/correcoes.py` + templates)

- Fila: itens de copiloto exibem ferramenta, alvo e **parâmetros como vieram**
  (leitura; decisão 3 — sem edição), agrupamento existente por `tipo` mantido
  (B1); badge de origem.
- Histórico: lista `origem`, ferramenta, alvo, decisão, autor, timestamp; filtro
  `desde`/`ate` reusado (T1–T4); estado vazio mantido (T3/E9).
- Guardas/erros: inalterados (403/409/404/422 — B4/B5/B6/B3).
- `chat.html`: sem elemento de status (decisão 7).
- Dívida F2B-27: `get_sync_session` move-se para `web/deps.py`; `ingestion_ui.py`
  e os 7 importers (`correcoes.py`, `chat.py`, `chat_ui.py`, `kpis.py`,
  `feedback.py`, `relatorios.py`, `web/__init__.py`) atualizados; reexport
  temporário **não** fica (imports corrigidos de uma vez).

---

## Data Models

### `ItemCorrecao` (estendida)

Ver componente 5. Relações: tudo pendurado em `Empresa` via `empresa_id`;
`decidido_por` → `User`. Itens `origem="copiloto"` adicionalmente carregam
`ferramenta` (chave no `CATALOGO_ACAO`) e `parametros` (canônicos, validados).

**Parâmetros canônicos:** dicionário com chaves fixas por declaração (`campos_alvo`
+ chave natural do alvo); serialização determinística (ordem de chaves fixa,
valores com a serialização canônica da F2) para que a igualdade de dedup seja
estável.

### Relação com `AuditLog`

`AuditLog` segue não purgado (AD-022); itens de ação decididos seguem a purga da
F2 (E8). A trilha da P2 é servida da própria `item_correcao` (origem/decisão/autor)
+ `AuditLog` como trilha canônica — mesma escolha da F2.

---

## Regras por domínio (declaração das 9 tools)

| Tool | Domínio | Classe | Alvo | Campos-alvo (mutação) | Efeito de execução |
| --- | --- | --- | --- | --- | --- |
| `gerenciar_inventario` | estoque | mutação | `StockItem` (sku) | `quantidade`, `minimo`, `local` | `StockRepository.upsert` com os campos declarados sobrepostos |
| `gerenciar_qualidade` | estoque | mutação | `StockItem` (sku) | `categoria` | `StockRepository.upsert` |
| `escalar_operacoes` | estoque | evento operacional | empresa/alvo opcional | — | evento operacional no catálogo fechado (sem mutação de catálogo) |
| `organizar_envio` | transporte | mutação | `TransportRecord` (código_rastreio) | `origem`, `destino`, `peso_kg`, `status` | `TransportRepository.upsert` (cria/atualiza o registro do envio) |
| `coordenar_operacoes` | transporte | evento operacional | empresa/alvo opcional | — | evento operacional (coordenação/priorização registrada) |
| `gerenciar_manuseio_especial` | transporte | mutação | `TransportRecord` | `status` | `TransportRepository.upsert` |
| `processar_devolucoes` | transporte | mutação | `TransportRecord` | `status` | `TransportRepository.upsert` (status de devolução) |
| `gerenciar_disrupcoes` | transporte | evento operacional | empresa/alvo opcional | — | evento operacional (ocorrência de disrupção registrada) |
| `regularizar_fornecedor` (face de ação de `tratar_conformidade`) | fornecedores | mutação | `Supplier` (fornecedor_id) | `categoria`, `prazo_dias`, `avaliacao`, `ativo` | `SupplierRepository.upsert` |

*(Atribuição de classe conforme decisão 2; proposta submetida à aprovação deste
Checkpoint 2. Nenhuma das 9 inclui efeito externo — F2c.)*

**Snapshot de conflito** = serialização canônica dos campos-alvo do alvo na
captura. Para tools de classe `evento_operacional` sem alvo de registro, o conflito
não se aplica (nada a sobrescrever); o alvo opcional, quando presente, é validado
tenant-scoped na captura.

---

## Error Handling Strategy

| Error Scenario | Handling | User Impact |
| --- | --- | --- |
| Ferramenta fora do catálogo (LLM inventou) | Captura recusa; ToolMessage neutra ao modelo | Sem efeito; resposta indica impossibilidade |
| Alvo inexistente / de outra empresa na captura | `AlvoCapturaInvalido`; ToolMessage neutra, sem vazar existência (E2) | Proposta não criada |
| Proposta idêntica repetida | Descartada idempotentemente; feedback referencia a proposta já pendente (E1/decisão 5) | Sem item duplicado |
| Papel não autorizado na decisão | 403, item inalterado (B4) | "Permissão insuficiente" |
| Item já decidido | 409, terminal (B5/E4) | Aviso de item encerrado |
| Alvo alterado/sumido entre captura e aprovação | `falhou` + evento, 409, sem escrita (C4/E3/E6) | Aviso de conflito |
| Falha na execução | Rollback + `falhou` em transação nova + evento (C3/E5) | Aviso de falha; dado intacto |
| Rejeição sem justificativa | 422 (B3) | Formulário reexibido |
| Sessão expirada na decisão | Redirect ao login; nenhuma escrita (E7) | Página de login |
| Fila/histórico vazios | Estado vazio claro (E9/T3) | Orientação |
| Quota de LLM estourada no turno | Comportamento da F2; nenhuma proposta criada | Mensagem de quota |

---

## Mitigação de riscos (spec `Risks` + lições)

| Risco | Mitigação no design |
| --- | --- |
| Vazamento de escrita pelo ReAct | Único ponto de execução é `_ferramentas_intermediarias`; wrapper de ação troca o executor; teste de contrato nos 3 especialistas afirma que tool de ação **não executa corpo** e que o terminal só é a tool comum |
| Parâmetros do LLM não confiáveis | Validação server-side (declaração `campos_alvo`), alvo resolvido por `empresa_id` da sessão, re-checagem na aprovação (L-048/L-068) |
| Proposta órfã em turno falho | Captura sem commit — UoW do turno (`registrar_turno`) comita proposta + turno juntos |
| Corrida de captura (2 turnos, mesma empresa) | Dedup re-checado na criação; hardening opcional com `travar_empresa` (padrão de quota da F2) |
| Corrida de decisão | Padrão F2: estado lido + `UPDATE ... WHERE status='pendente'` + rowcount |
| Migração | `alembic revision` usa post_write_hooks; revisão vazia → reimportar `sa`/`op` (L-059/Gotchas) |
| Dialeto | Fixtures de banco existentes; não amarrar a SQLite (L-038); UUID hex canônico em asserts (L-061) |
| Funções >50 linhas | `CorrectionService.aprovar` já no limite — despacho por origem extraído em helper próprio (L-066: medir por AST após edição) |

---

## Tech Decisions

| Decision | Choice | Rationale |
| --- | --- | --- |
| Onde entra a captura | Interceptação do executor no loop (`agents/base.py`) via wrapper | AD-002 garantido por construção; mantém `correcoes` fora de `agents` por import direto |
| Onde moram as ferramentas de ação | Fábricas em `tools/` (camada agents), como as de leitura | Mesmo padrão; `CopilotService` injeta por requisição |
| Fila/modelo | Estender `ItemCorrecao` com `origem`/`ferramenta`/`parametros` (nullable) | Reuso obrigatório da story; zero tabela nova; máquina de estados intacta |
| Dedup de ação | Pendente equivalente = empresa+ferramenta+alvo+parâmetros canônicos → descarta | Decisão 5 (diferente da regra "sticky" da completude da F2 — ambas coexistem) |
| Semântica de execução | Registro declarativo (`CATALOGO_ACAO`) com classe + campos-alvo + executor | Decisão 2; valida parâmetros e define snapshot de conflito |
| Feedback no chat | ToolMessage fixa; sem status no chat | Decisão 7; SSE inalterado |
| Aprovador | Guardas da F2 sem aprovador distinto | Decisão 4 |
| Eventos | 5 novos no catálogo fechado `EVENTOS` | F2B-15; padrão F2 |
| REPL | Intocado, mock/read-only, sem tools de ação | Decisão 6 |
| Dívidas | `get_sync_session` → `web/deps.py`; mock `TOOLS` escopado ao REPL; registro da constraint quitado | ROADMAP F2b / STATE |

## Como o AD-002 é preservado (contrato de teste — F2B-25)

1. Tool de ação vinculada, mas **nunca executada**: o único caminho de execução de
   tools intermediárias intercepta o wrapper de ação e registra proposta.
2. Teste de contrato atualizado (E10): o conjunto vinculado aos especialistas
   **contém** as tools de ação, e o teste afirma que nenhuma mutação ocorre no
   caminho do chat — o contrato passa de "sem tool de escrita" para "nenhuma
   escrita sem aprovação".
3. `test_chat_turno_nao_gera_eventos_de_correcao` é atualizado: eventos de
   *proposta* são permitidos; eventos de *escrita* (`acao_aplicada` etc.) continuam
   proibidos no caminho do chat.
4. REPL continua com `TOOLS` mock read-only; teste afirma ausência de tool de ação
   no REPL (decisão 6).
