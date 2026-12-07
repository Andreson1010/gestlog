# F2b — Tools de escrita HITL (AD-010) — Technical Spec

**Path:** `docs/specs/features/f2b-tools-escrita/spec.md`
**TLC scope:** complex
**Based on story:** o copiloto web propõe ações do inventário AD-010 como itens pendentes na fila HITL da F2; escrita só ocorre após aprovação humana registrada, com auditoria por empresa (AD-002).
**Status:** Awaiting human approval

---

## Problem Statement

Na F1 o copiloto nasceu read-only: recomenda e explica, mas não age. O design da F1
(AD-010, `docs/specs/features/f1-mvp/design.md`) já definiu o inventário de tools de
escrita/ação por domínio, porém nenhuma delas é executável pelo grafo, e o loop ReAct
(`src/gestlog/agents/base.py`) executa de imediato toda tool intermediária — não
existe caminho de "ação pendente". A F2 entregou toda a infraestrutura de escrita
com aprovação (`ItemCorrecao`, fila `/correcoes`, `CorrectionService`, auditoria por
empresa, retenção), mas cobre apenas a correção/completude de cadastros.

A F2b conecta os dois mundos: cada ação sugerida por um especialista vira um item
aguardando decisão humana na fila HITL; a escrita só acontece depois da aprovação
registrada (quem aprovou, papel, quando), com auditoria por empresa.

> **Princípio fundamental (AD-002):** escrita automática disparada pelo LLM é
> **proibida**. É o requisito que define a story, não uma decisão desta spec:
> nenhuma tool do catálogo de ação pode produzir efeito dentro do loop ReAct.

## Goals

- [ ] Nenhuma tool de escrita/ação do inventário AD-010 executa automaticamente no
      loop ReAct do especialista (AD-002) — F2B-02.
- [ ] Toda ação proposta pelo copiloto vira item pendente na fila HITL da empresa,
      com domínio, alvo, parâmetros e justificativa suficientes para decisão
      consciente — F2B-04.
- [ ] A escrita/execução só ocorre após aprovação registrada (quem, papel, quando);
      rejeição exige justificativa — F2B-09/F2B-10.
- [ ] Cada execução aprovada gera trilha de auditoria por empresa no catálogo
      fechado de eventos — F2B-15.
- [ ] Isolamento por `empresa_id` em toda a cadeia (captura, decisão, execução),
      com a empresa resolvida no servidor — F2B-07/F2B-13/F2B-14.
- [ ] Infra da F2 reusada, não duplicada: modelo de item, fila `/correcoes`,
      guardas de papel, dedup/idempotência, auditoria e retenção — F2B-08,
      F2B-11, F2B-12, F2B-23.
- [ ] Dívidas técnicas do épico quitadas: `get_sync_session` → `web/deps.py`,
      mock `TOOLS` escopado ao REPL, registro da constraint de `conversation`
      quita — F2B-26/27/28.

## Out of Scope

| Feature | Reason |
|---------|--------|
| Escrita disparada pelo próprio LLM, sem aprovação | Viola AD-002 — proibida por princípio |
| Envio externo de `enviar_resposta_logistica` | Épico F2c (efeito irreversível, requisitos próprios) |
| Alterar/reescrever o fluxo de decisão da F2 (fila, guardas, retenção) | Reuso — a infra existente é apenas estendida para itens de ação |
| Aprovação em lote / regras de auto-aprovação | Decisão humana por item é o núcleo |
| Edição de parâmetros antes da aprovação | Decisão 3 do Checkpoint 1: aprovador decide sobre os parâmetros como vieram |
| Integrações de API em tempo real (TMS/ERP/WMS) | F3; as tools operam sobre os dados importados do tenant |
| Alertas proativos / ações em background | F4 |
| Novos domínios além dos 3 especialistas existentes | Fora do épico |
| Estados da máquina, schema da tabela, nomes de função/constantes | Decisões de design — `design.md` |
| REPL/CLI executando ações | Decisão 6: REPL permanece mock/read-only (dívida registrada, não quitada) |
| Acompanhamento de status de ação no chat | Decisão 7: acompanhamento fica só na fila |

---

## User Stories

> Reprodução fiel das 4 user stories aprovadas (`story.md`, Checkpoint 1 fechado em
> 2026-12-07). Os códigos A1..A6, B1..B6, C1..C6, T1..T4 referenciam as acceptance
> criteria na tabela de rastreabilidade. Nenhuma criterion foi reaberta ou
> reinterpretada; as 7 decisões do Checkpoint 1 estão marcadas onde se aplicam.

### P1: Ação proposta pelo copiloto vira item pendente — nada executa na hora ⭐ MVP

**User Story**: Como operador logístico, quero que toda ação que o copiloto propõe
nos domínios estoque, transporte e fornecedores apareça como item aguardando
aprovação — em vez de ser executada na hora —, para que nada seja escrito nos meus
dados sem uma decisão humana.

**Acceptance Criteria**:

1. (A1) WHEN um especialista precisa de uma ação de escrita/ação do inventário
   AD-010 THEN o sistema SHALL registrar a chamada como item pendente na fila HITL
   da empresa, **sem executar qualquer efeito de escrita**.
2. (A2) WHEN o loop ReAct do especialista executa THEN o sistema SHALL garantir que
   nenhuma tool de escrita produza efeito antes da aprovação (AD-002).
3. (A3) WHEN a chamada da ação é capturada THEN o item SHALL conter o domínio/tipo
   da ação, o alvo e os parâmetros suficientes para o aprovador entender exatamente
   o que mudaria.
4. (A4) WHEN o especialista devolve a resposta final THEN o sistema SHALL comunicar
   ao operador, no chat, que a ação foi proposta e aguarda decisão humana
   (decisão 7: apenas "ação proposta, aguarda decisão").
5. (A5) WHEN já existe item pendente equivalente (mesma empresa, mesmo tipo e mesmo
   alvo) THEN o sistema SHALL tratar a duplicata em vez de empilhar itens idênticos
   (decisão 5: chamada idêntica sobre pendente equivalente é **descartada** —
   idempotente; não atualiza nem empilha).
6. (A6) WHEN a ação é capturada THEN a resolução da empresa SHALL acontecer no
   servidor (contexto da sessão), nunca a partir de identificadores enviados pelo
   cliente.

**Independent Test**: operador pede uma ação via chat; um item pendente aparece na
fila correta, nenhum dado alvo foi alterado e a resposta do chat indica que a ação
aguarda aprovação.

### P1: Aprovador decide as ações propostas na fila HITL ⭐ MVP

**User Story**: Como aprovador autorizado (admin ou gestor), quero ver na fila de
correções as ações propostas pelo copiloto — com o que cada uma altera e por quê —
para aprovar ou rejeitar cada uma com justificativa de forma consciente.

**Acceptance Criteria**:

1. (B1) WHEN existe item de ação pendente THEN a fila SHALL exibi-lo agrupado por
   tipo/domínio, com alvo, mudança proposta e a justificativa da sugestão.
2. (B2) WHEN o aprovador autorizado aprova um item THEN o sistema SHALL registrar a
   decisão com usuário, papel e timestamp — e a escrita só ocorre **depois** da
   aprovação registrada.
3. (B3) WHEN o aprovador autorizado rejeita um item THEN o sistema SHALL exigir
   justificativa e registrar a decisão com usuário, papel e timestamp.
4. (B4) WHEN um usuário sem papel autorizado tenta aprovar ou rejeitar THEN o
   sistema SHALL negar (403) sem alterar o item. (Decisão 4: quem pediu a ação PODE
   aprová-la, desde que tenha papel admin/gestor — sem exigência de aprovador
   distinto.)
5. (B5) WHEN um item já decidido recebe nova decisão THEN o sistema SHALL recusá-la,
   tratando o item como terminal.
6. (B6) WHEN um item de outra empresa é acessado THEN o sistema SHALL negar sem
   vazar a existência do recurso.

**Independent Test**: aprovar um item e rejeitar outro com justificativa; ver as
decisões registradas com autor, papel e timestamp; tentar decidir sem o papel
autorizado e re-decidir um item já decidido.

### P1: Executar a ação aprovada com trilha por empresa ⭐ MVP

**User Story**: Como admin da conta, quero que a ação aprovada seja executada sobre
os dados da minha empresa e que fique registrado quem aprovou, para confiar que toda
escrita foi deliberada e rastreável.

**Acceptance Criteria**:

1. (C1) WHEN um item é aprovado THEN o sistema SHALL executar a ação sobre o alvo,
   restrito à empresa da sessão.
2. (C2) WHEN a execução é aplicada THEN o sistema SHALL registrar auditoria por
   empresa — evento do catálogo fechado contendo ação, alvo, aprovador e timestamp.
3. (C3) WHEN a execução falha THEN o sistema SHALL reverter qualquer efeito parcial
   (rollback), sinalizar o item como falhado e registrar a falha na trilha — sem
   escrita parcial.
4. (C4) WHEN o alvo foi alterado entre a captura da sugestão e a aprovação THEN o
   sistema SHALL detectar o conflito em vez de sobrescrever às cegas (comportamento
   anti-concurrent-write da F2).
5. (C5) WHEN a execução conclui (aplicada ou falhada) THEN o item SHALL sair da fila
   de pendentes e aparecer no histórico.
6. (C6) WHEN a auditoria de uma execução é registrada THEN o detalhe SHALL conter
   apenas os metadados necessários, sem PII desnecessária.

**Independent Test**: aprovar uma ação, confirmar o efeito no dado do tenant e a
entrada de auditoria com autor e timestamp; simular falha de execução e confirmar
que o dado permanece intacto; alterar o alvo entre captura e decisão e confirmar o
conflito detectado.

### P2: Consultar a trilha de ações do copiloto

**User Story**: Como gestor de logística, quero consultar o histórico das ações
propostas pelo copiloto e suas decisões, para auditar quem mandou fazer o quê, quem
aprovou e quando.

**Acceptance Criteria**:

1. (T1) WHEN o gestor consulta o histórico THEN o sistema SHALL listar os itens com
   origem (copiloto), tipo/domínio, alvo, decisão, autor da decisão e timestamp.
2. (T2) WHEN o gestor filtra por período THEN o sistema SHALL respeitar o filtro,
   sempre dentro da empresa.
3. (T3) WHEN não há ações no período THEN o sistema SHALL exibir estado vazio.
4. (T4) WHEN itens de outra empresa são consultados THEN o sistema SHALL nunca
   exibi-los.

**Independent Test**: propor duas ações via chat, decidir ambas e vê-las no
histórico com autores e timestamps, confirmando o isolamento por empresa.

---

## Catálogo de tools de ação (decisão 1)

As **9 tools de ação do AD-010** (F1, `docs/specs/features/f1-mvp/design.md` —
catálogo) são o catálogo final, aprovado no Checkpoint 1. A checagem read-only de
`tratar_conformidade` (F1) permanece; a **face de ação de regularização** é a 9ª
tool (nome canônico em `design.md`). `enviar_resposta_logistica` (envio externo) é
**F2c** — fora do catálogo de ação deste épico.

**Semântica de materialização (decisão 2):** definida **por tool** — cada tool
declara seu efeito de execução em uma de três classes:

| Classe | Efeito de execução (após aprovação) |
| --- | --- |
| **Mutação de dado** | Escreve no catálogo do tenant (`upsert` via repositório) + trilha de auditoria |
| **Evento operacional** | Registra o evento operacional no trilho auditável por empresa (catálogo fechado) sem mutar dados de catálogo |
| **Só trilha** | Apenas a trilha da decisão/execução; nenhum efeito adicional |

A atribuição por tool abaixo é a declaração exigida pela decisão 2; o detalhe de
execução (campos escritos, resolução de alvo, parâmetros) fica em `design.md`.

| # | Tool (nome canônico AD-010) | Domínio | Semântica declarada |
| --- | --- | --- | --- |
| 1 | `gerenciar_inventario` | estoque | Mutação de dado |
| 2 | `gerenciar_qualidade` | estoque | Mutação de dado |
| 3 | `escalar_operacoes` | estoque | Evento operacional |
| 4 | `organizar_envio` | transporte | Mutação de dado |
| 5 | `coordenar_operacoes` | transporte | Evento operacional |
| 6 | `gerenciar_manuseio_especial` | transporte | Mutação de dado |
| 7 | `processar_devolucoes` | transporte | Mutação de dado |
| 8 | `gerenciar_disrupcoes` | transporte | Evento operacional |
| 9 | face de ação de `tratar_conformidade` (regularização de fornecedor) | fornecedores | Mutação de dado |

Requisitos associados: F2B-01 (catálogo + vinculação ao copiloto web),
F2B-03 (semântica por tool), F2B-14 (execução restrita à empresa), F2B-15 (trilha).
**Fronteira:** nenhuma das 9 produz efeito fora do tenant (sem envio externo — F2c).

**Catálogo fechado de eventos de auditoria** — novos eventos semânticos exigidos
(nomes de constantes em `design.md`, padrão dos eventos `correcao_*` da F2):

| Evento semântico | Quando | `detalhe` |
| --- | --- | --- |
| Proposta de ação | Captura no loop (F2B-02) | ferramenta, domínio, alvo, item_id — sem parâmetros completos nem texto livre |
| Aprovação de ação | Decisão de aprovar registrada (F2B-09) | item_id, ferramenta, domínio, alvo |
| Rejeição de ação | Decisão de rejeitar registrada (F2B-10) | item_id, ferramenta, domínio, alvo |
| Aplicação de ação | Execução concluída (F2B-15) | item_id, ferramenta, domínio, alvo, aprovador |
| Falha de ação | Execução/conflito/alvo ausente (F2B-16) | item_id, motivo (código, não texto livre) |

O `detalhe` **nunca** carrega parâmetros completos da chamada do LLM, justificativa
ou motivo de rejeição (texto livre) nem PII (F2B-15/C6) — o parâmetro completo fica
no item, referenciável por `item_id` (mesma regra da F2, `audit/eventos.py`).

---

## Edge Cases

Da story (códigos E1..E10 na rastreabilidade):

- (E1) WHEN o especialista propõe a mesma ação mais de uma vez na mesma resposta
  THEN o sistema SHALL não criar itens idênticos duplicados. → F2B-06
- (E2) WHEN os parâmetros da ação apontam para registro inexistente ou de outra
  empresa THEN o sistema SHALL recusar a captura sem vazar a existência do recurso.
  → F2B-20
- (E3) WHEN o alvo da ação é alterado ou reimportado entre a captura e a decisão
  THEN o sistema SHALL detectar o conflito, sem escrita às cegas. → F2B-17
- (E4) WHEN dois aprovadores decidem o mesmo item em paralelo THEN apenas uma
  decisão SHALL prevalecer; a outra SHALL ser recusada. → F2B-12
- (E5) WHEN a execução aprovada falha no meio THEN rollback — nenhum efeito parcial
  fica visível. → F2B-16
- (E6) WHEN o alvo da ação deixa de existir antes da aprovação THEN o item SHALL ser
  encerrado sem escrita e com aviso. → F2B-21
- (E7) WHEN a sessão expira durante a decisão THEN o sistema SHALL redirecionar ao
  login sem aplicar qualquer escrita. → F2B-22
- (E8) WHEN itens decididos alcançam o prazo de retenção THEN a política de retenção
  da F2 se aplica (purga de itens decididos). → F2B-23
- (E9) WHEN a fila está vazia THEN o sistema SHALL exibir estado vazio claro.
  → F2B-24
- (E10) WHEN o teste de aceitação da F2 que trava o chat como read-only roda THEN
  ele quebra e SHALL ser atualizado: o contrato passa a ser **"nenhuma escrita sem
  aprovação"**, e não mais "nenhuma tool de escrita presente no catálogo". → F2B-25

---

## Requirement Traceability

| Requirement ID | Requisito | Critérios cobertos | Status |
| --- | --- | --- | --- |
| F2B-01 | Catálogo de ação: as 9 tools do AD-010 existem como tools de ação vinculadas ao copiloto web, por domínio (decisão 1) | A1, A2 | Pending |
| F2B-02 | Captura no loop ReAct: chamada a tool de ação não executa corpo — vira item pendente (AD-002), inclusive chamadas em lote e repetidas no mesmo turno | A1, A2, E1 | Pending |
| F2B-03 | Semântica de materialização declarada por tool (mutação / evento operacional / só trilha) e honrada na execução (decisão 2) | C1, C2 | Pending |
| F2B-04 | Item pendente contém domínio/tipo, alvo, parâmetros e justificativa suficientes para decisão consciente | A3, B1 | Pending |
| F2B-05 | Feedback do chat é apenas "ação proposta, aguarda decisão humana"; nenhum status/acompanhamento no chat (decisão 7) | A4 | Pending |
| F2B-06 | Idempotência: chamada idêntica sobre pendente equivalente (mesma empresa, tipo e alvo) é descartada — não atualiza, não empilha (decisão 5) | A5, E1 | Pending |
| F2B-07 | Empresa resolvida no servidor (contexto da sessão), nunca de identificadores do cliente, em toda a cadeia (captura, decisão, execução) | A6, T4 | Pending |
| F2B-08 | Fila `/correcoes` (reuso da F2) exibe itens de ação agrupados por tipo/domínio, com alvo, mudança proposta e justificativa | B1 | Pending |
| F2B-09 | Aprovação registra decisão com usuário, papel e timestamp; a escrita só ocorre depois da aprovação registrada | B2, C1 | Pending |
| F2B-10 | Rejeição exige justificativa e registra decisão com usuário, papel e timestamp | B3 | Pending |
| F2B-11 | Guarda de papel reusada: só admin/gestor decide (403 caso contrário, sem alterar o item); quem pediu pode aprovar se admin/gestor (decisão 4) | B4 | Pending |
| F2B-12 | Item decidido é terminal: nova decisão recusada (409) sem alterar o estado | B5, E4 | Pending |
| F2B-13 | Acesso/execução cross-tenant negado (404) sem vazar a existência do recurso | B6, T4, E2 | Pending |
| F2B-14 | Execução da ação aprovada restrita ao `empresa_id` da sessão e ao alvo validado | C1 | Pending |
| F2B-15 | Auditoria por empresa com evento do catálogo fechado (ação, alvo, aprovador, timestamp); `detalhe` sem PII nem texto livre | C2, C6, T1 | Pending |
| F2B-16 | Falha de execução: rollback de efeito parcial, item marcado `falhado`, falha registrada na trilha | C3, E5 | Pending |
| F2B-17 | Conflito anti-concurrent-write entre captura e aprovação detectado (snapshot do alvo), sem sobrescrever às cegas | C4, E3 | Pending |
| F2B-18 | Item concluído (aplicado/falhado) sai da fila de pendentes e aparece no histórico | C5 | Pending |
| F2B-19 | Histórico/trilha lista origem (copiloto), tipo/domínio, alvo, decisão, autor e timestamp; filtro por período dentro da empresa; estado vazio quando nada no período | T1, T2, T3 | Pending |
| F2B-20 | Captura recusa parâmetros apontando registro inexistente ou de outra empresa, sem vazar existência | E2 | Pending |
| F2B-21 | Alvo que deixa de existir antes da aprovação: item encerrado sem escrita, com aviso | E6 | Pending |
| F2B-22 | Sessão expirada durante decisão: redireciona ao login, sem escrita | E7 | Pending |
| F2B-23 | Retenção da F2 aplicada aos itens de ação decididos (purga por `Empresa.retention_days`) | E8 | Pending |
| F2B-24 | Fila vazia exibe estado vazio claro | E9, T3 | Pending |
| F2B-25 | Contrato de teste atualizado: "nenhuma escrita sem aprovação" (teste read-only da F2 revisado no épico) | E10 | Pending |
| F2B-26 | REPL/CLI permanece mock/read-only (decisão 6): nenhuma tool de ação é vinculada ao REPL; mock `TOOLS` escopado ao REPL (nenhum mock de escrita) | Decisão 6 · Notas de planejamento | Pending |
| F2B-27 | Dívida `get_sync_session` quitada: movida para `web/deps.py`, imports atualizados | Notas de planejamento (ROADMAP F2b) | Pending |
| F2B-28 | Dívida de registro quita: constraint `UniqueConstraint(empresa_id, user_id)` de `conversation` (já existente em modelo+migração) marcada como quitada em STATE/ROADMAP | Notas de planejamento (ROADMAP F2b) | Pending |

**Cobertura:** 28 requisitos; todos mapeados a ≥1 critério da story (22 ACs, 10
edge cases, 7 decisões do Checkpoint 1, notas de planejamento). Resultado do gate:
seção final.

---

## Data Model Changes

Extensão **mínima** do modelo da F2 (reuso obrigatório — nada de tabela nova da
fila; máquina de estados inalterada):

- `ItemCorrecao` (tabela `item_correcao`) ganha colunas nullable:
  - `origem` — `completude` (default, itens legados da F2) | `copiloto` (itens de
    ação da F2b);
  - `ferramenta` — nome canônico da tool de ação (nullable; `None` em itens de
    completude);
  - `parametros` — parâmetros canônicos da chamada, serializados (nullable).
- Máquina de estados permanece a da F2: `pendente → aprovado → aplicado|falhou`,
  `pendente → rejeitado`; terminais imutáveis (B5).
- Migração Alembic nova (post_write_hooks do `alembic.ini` cuidam de ruff+black).
- Nenhum schema novo além disso; detalhes de tipos/índices em `design.md`.

## Process / Background Flow

**Happy path (ação → decisão → escrita):**

1. Operador pergunta no chat web; `CopilotService` roda o grafo com as tools do
   tenant **de leitura + as 9 tools de ação** (vinculadas, mas interceptadas).
2. O especialista chama uma tool de ação: o loop ReAct **não executa o corpo** — o
   serviço de captura valida alvo/parâmetros dentro da empresa, aplica a idempotência
   (decisão 5) e materializa item `pendente` com `origem=copiloto` (A1–A3, A5–A6).
3. A ToolMessage devolvida ao modelo comunica o feedback fixo de proposta; a resposta
   final do especialista informa que a ação aguarda decisão humana (A4, decisão 7).
4. Aprovador admin/gestor vê o item na fila `/correcoes` (agrupado, com mudança
   proposta e justificativa — B1) e decide: aprovar (decisão registrada → execução
   da semântica declarada da tool → auditoria na mesma transação; B2/C1–C2) ou
   rejeitar com justificativa (B3).
5. Item concluído sai da fila e aparece no histórico com origem, decisão, autor e
   timestamp (C5, T1–T4).

**Failure path — execução falha:** rollback de qualquer efeito parcial, item
`falhado`, falha registrada na trilha, dado anterior intacto (C3/E5).

**Failure path — conflito:** alvo alterado/reimportado (ou sumido) entre captura e
aprovação → conflito detectado por snapshot, item encerrado sem escrita e com aviso
(C4/E3/E6).

**Failure path — captura inválida:** parâmetros apontando registro inexistente ou
de outra empresa → captura recusada sem vazar existência (E2); chamada idêntica
repetida → descartada idempotentemente (E1).

## API Changes

**Nenhuma rota nova.** As rotas da F2 são reusadas com comportamento estendido:

| Rota | Mudança |
| --- | --- |
| `GET /correcoes` | Exibe itens `origem=copiloto` com alvo, parâmetros como vieram (leitura) e justificativa |
| `POST /correcoes/{item_id}/decisao` | Inalterada (mesmos guardas/erros); para itens de ação despacha o executor declarado |
| `GET /correcoes/historico` | Lista itens de ação com origem, decisão, autor, timestamp; filtro período mantido |

O chat (`GET /chat/stream`) continua SSE com a mesma forma de resposta; nenhum
evento de status de ação é adicionado ao chat (decisão 7).

## Frontend Changes

- `web/templates/correcoes.html`: exibição de parâmetros "como vieram" (sem
  edição — decisão 3), badge de origem; estado vazio mantido.
- `web/templates/correcoes_historico.html`: coluna origem (copiloto/completude).
- `web/templates/chat.html`: sem mudança de status (decisão 7); a mensagem de
  proposta emerge do texto do especialista.
- Nav: entrada "Correções" existente (flag `pode_aprovar`) permanece.

## Tests Required

**Unit (fake model / fake repo):** interceptação no loop ReAct (nenhuma tool de
ação executa corpo; ToolMessage de feedback; chamadas em lote); fábricas de tools
de ação por domínio (validação de parâmetros, marcação de ação); registro
declarativo de materialização; catálogo de eventos (valores novos em `EVENTOS`);
idempotência de captura (fake repo).

**Integration (SQLite em memória; Postgres na matriz de dialetos):** serviço de
captura (validação de alvo tenant-scoped, dedup, criação de item com `origem`);
executor de ações por semântica (upsert/evento, snapshot de conflito, alvo ausente,
rollback com falha); fila/histórico web (exibição, guardas 403/409/404/422,
terminal, paralelismo de decisão); retenção sobre itens de ação decididos;
migração (1 asserção por coluna em `upgrade` **e** `downgrade`).

**Edge case:** captura repetida na mesma resposta; alvo alterado entre captura e
aprovação; alvo sumido; dois aprovadores em paralelo; falha no meio da execução;
sessão expirada; cross-tenant; fila/histórico vazios.

**Testes existentes que quebram e serão atualizados (E10/F2B-25):**
`tests/acceptance/test_f2_hitl_chat.py::test_chat_read_only_sem_tool_de_escrita`
(assert de conjunto read-only → novo contrato "nenhuma escrita sem aprovação");
`test_chat_turno_nao_gera_eventos_de_correcao` (o chat agora pode gerar eventos de
proposta — assert ajustado ao novo catálogo).

**E2E (aceitação P1/P2):** propor ação via chat → item pendente na fila → aprovar →
efeito no dado do tenant + auditoria; rejeitar com justificativa; isolamento por
empresa; histórico com filtro de período.

## Files That Will Change

| File | Change type | Why |
| --- | --- | --- |
| `src/gestlog/agents/base.py` | Modifica | Interceptação de tools de ação no loop ReAct (mecanismo de captura) |
| `src/gestlog/tools/inventory.py` | Modifica | Fábrica das 3 tools de ação de estoque (tenant-scoped) |
| `src/gestlog/tools/transport.py` | Modifica | Fábrica das 5 tools de ação de transporte |
| `src/gestlog/tools/suppliers.py` | Modifica | Fábrica da face de ação de `tratar_conformidade` (checagem read-only mantida) |
| `src/gestlog/copilot/service.py` | Modifica | `tools_por_dominio` inclui tools de ação com serviço de captura (`user_id` da sessão) |
| `src/gestlog/correcoes/` | Modifica/novo | Serviço de captura + registro declarativo de materialização + executor de ações (extensão de `servico.py`) |
| `src/gestlog/repositories/correcoes.py` | Modifica | Busca de pendente equivalente (dedup por ferramenta/alvo/parâmetros) |
| `src/gestlog/audit/eventos.py` | Modifica | Novos eventos no catálogo fechado `EVENTOS` |
| `src/gestlog/db/models.py` | Modifica | Colunas `origem`/`ferramenta`/`parametros` em `ItemCorrecao` |
| `alembic/versions/*` | Novo | Migração das colunas (com post_write_hooks) |
| `src/gestlog/web/correcoes.py` | Modifica | Exibição de parâmetros/origem na fila e histórico |
| `src/gestlog/web/templates/*.html` | Modifica | Templates citados em Frontend Changes |
| `src/gestlog/web/deps.py` | Novo | Dívida: `get_sync_session` movido para cá (F2B-27) |
| `src/gestlog/web/ingestion_ui.py` + importers | Modifica | Fonte da dívida atualizada |
| `tests/**` | Novo/modifica | Testes co-localizados + atualização do contrato read-only (F2B-25) |
| `docs/specs/project/STATE.md` | Modifica | Quitação do registro da dívida da constraint (F2B-28) |

## Risks

- **Vazamento de escrita pelo ReAct:** o loop executa qualquer tool vinculada
  (`agents/base.py:96-119`). A interceptação deve cobrir o caminho intermediário
  (lote) e garantir que a tool de ação nunca seja confundida com a tool terminal
  (`enviar_resposta_logistica`) — teste de contrato com `fake_model_cls` cobre os
  três especialistas.
- **Parâmetros vindos do LLM não são confiáveis:** validação server-side de alvo e
  parâmetros na captura e de novo na aprovação; alvo resolvido sempre pelo
  `empresa_id` da sessão (lições L-048/L-068 — nunca confiar em identificadores
  enviados/reproduzidos pelo cliente).
- **Transação do turno:** a captura acontece dentro do turno do chat (mesma
  `Session` do `CopilotService`); itens de proposta devem commitar junto ao turno —
  proposta órfã em turno falho é estado proibido.
- **Corrida de captura:** dois turnos simultâneos da mesma empresa podem disputar o
  dedup; mitigação com o padrão de lock da F2 (`travar_empresa`) ou re-cheque na
  criação (decisão em `design.md`).
- **Corrida de decisão:** dois aprovadores em paralelo — padrão da F2 (checagem de
  estado lido + hardening `UPDATE ... WHERE status='pendente'` + rowcount).
- **Migração:** revisão gerada vazia nasce sem `sa`/`op` (ruff remove) — reimportar
  antes de preencher `upgrade()`; 1 asserção por coluna em upgrade e downgrade
  (L-037).
- **Dialeto:** testes de banco em SQLite e Postgres (matriz de dialetos) — não
  amarrar fixture só a um dialeto (L-038); UUIDs em mensagens/erros em hex canônico
  (L-061).
- **Conflito de nomes no catálogo de eventos:** `registrar_evento` valida contra
  `EVENTOS`; valores novos devem ser únicos e sem colisão com os semânticos
  existentes.
- **Fronteira F2c:** `organizar_envio` muta dados do tenant, mas **não** envia
  nada externamente; teste de contrato afirmará a ausência de qualquer efeito
  externo.
- **Cobertura:** gate de 80% (`--cov-fail-under`) — novas ferramentas/serviços
  precisam de testes co-localizados ou o gate vermelho.

## Open Questions

Nenhum bloqueante. A atribuição de semântica por tool (decisão 2) é a declaração
exigida pelo Checkpoint 1 e segue para aprovação humana neste Checkpoint 2; nomes
de constantes/funções, schema detalhado e estados são decisões de `design.md`
(out of scope da story).

---

## Success Criteria

- [ ] Nenhum dado do tenant muda sem decisão humana registrada: teste E2E prova que
      propor ação via chat não altera o alvo, e que só aprovar muda (F2B-02/09/14).
- [ ] As 9 tools do AD-010 estão vinculadas ao copiloto web e nenhuma executa efeito
      no loop ReAct (contrato "nenhuma escrita sem aprovação" verde — F2B-01/25).
- [ ] Fila e histórico exibem itens de ação com origem, parâmetros como vieram,
      decisão, autor e timestamp; isolamento por empresa nas duas visões
      (F2B-08/18/19).
- [ ] Cada execução aprovada gera evento do catálogo fechado por empresa, sem PII no
      `detalhe` (F2B-15).
- [ ] Idempotência verificada: chamada idêntica repetida é descartada, não empilha
      (F2B-06).
- [ ] Dívidas quitadas: `get_sync_session` em `web/deps.py`, mock `TOOLS` escopado
      ao REPL, registro da constraint atualizado (F2B-26/27/28).
- [ ] Gate completo verde: `uv run pytest` (80% cobertura), `ruff check`,
      `black --check` (limite de 50 linhas/função respeitado).
- [ ] Retenção da F2 purga itens de ação decididos no prazo (F2B-23).

---

## Gate de rastreabilidade (Checkpoint 2)

| Cobertura | Resultado |
| --- | --- |
| 22 acceptance criteria da story → requisito(s) | 22/22 cobertos (A1–A6 → F2B-01/02/03/04/05/06/07; B1–B6 → F2B-08..13; C1–C6 → F2B-03/09/14/15/16/17/18; T1–T4 → F2B-19/07/13/24/15) |
| 10 edge cases da story → requisito(s) | 10/10 cobertos (E1..E10 → F2B-06/20/17/12/16/21/22/23/24/25) |
| 7 decisões do Checkpoint 1 → requisito(s) | 7/7 implementadas (D1→F2B-01, D2→F2B-03, D3→Out of Scope+F2B-08, D4→F2B-11, D5→F2B-06, D6→F2B-26, D7→F2B-05) |
| Requisitos sem critério de origem | 0 (F2B-27/28 ancorados nas notas de planejamento da story) |
| Especificações sem requisito | 0 — toda seção (catálogo, eventos, fluxos, API, frontend, testes) referencia IDs |

**Gate: PASS.**
