# F2b — Tools de escrita HITL (AD-010) — Story

**Path:** docs/specs/features/f2b-tools-escrita/story.md
**Épico:** F2b (próximo épico após M2 — ROADMAP)
**Based on:** ROADMAP F2b · AD-002 (toda escrita passa por decisão humana — **requisito fundamental, não decisão**) · AD-010 (inventário de tools de escrita/ação do design da F1)
**Status:** Aprovada — Checkpoint 1 fechado em 2026-12-07 (story + 7 decisões)

---

## Problem Statement

Na F1 o copiloto nasceu read-only: recomenda e explica, mas não age. O design da F1
(AD-010) já definiu o inventário de tools de escrita/ação por domínio — estoque,
transporte, fornecedores —, porém nenhuma delas é hoje executável pelo grafo, e o
comportamento atual do loop ReAct **executa de imediato toda tool intermediária**:
não existe caminho de "ação pendente". A F2 entregou toda a infraestrutura de
escrita com aprovação (fila de correções, decisão com quem/papel/quando,
auditoria por empresa, retenção), mas cobre apenas a correção/completude de
cadastros.

Resultado: o operador conversa com o copiloto sobre algo que exige uma ação
concreta (ajustar nível de estoque, organizar um envio, regularizar um
fornecedor) e o copiloto só devolve texto — a ação fica para o operador executar
manualmente, sem rastreabilidade de quem mandou fazer o quê.

A F2b conecta os dois mundos: **cada ação sugerida por um especialista vira um
item aguardando decisão humana na fila HITL; a escrita só acontece depois da
aprovação registrada (quem aprovou, papel, quando), com auditoria por empresa.**

> **Princípio fundamental (AD-002):** escrita automática disparada pelo LLM é
> **proibida**. Isto não é uma decisão de design desta story — é o requisito que
> define a story. Nenhuma tool de escrita do inventário AD-010 pode produzir
> efeito dentro do loop ReAct.

## Goals

- [ ] Nenhuma tool de escrita/ação do inventário AD-010 executa automaticamente
      no loop ReAct do especialista (AD-002).
- [ ] Toda ação proposta pelo copiloto vira item pendente na fila HITL da
      empresa, com domínio, alvo, parâmetros e justificativa suficientes para
      decisão consciente.
- [ ] A escrita/execução só ocorre após aprovação registrada (quem, papel,
      quando); rejeição exige justificativa.
- [ ] Cada execução aprovada gera trilha de auditoria por empresa usando o
      catálogo fechado de eventos.
- [ ] O isolamento por empresa é mantido em toda a cadeia: captura da ação,
      decisão e execução — a empresa é resolvida no servidor, nunca a partir de
      identificadores do cliente.
- [ ] A infra da F2 é reusada, não duplicada: modelo de item de correção, fila
      `/correcoes`, guardas de papel (admin/gestor), dedup/idempotência,
      auditoria e retenção de itens decididos.

## Out of Scope

| Item | Motivo |
| --- | --- |
| Escrita disparada pelo próprio LLM, sem aprovação | Viola AD-002 — proibida por princípio |
| Envio externo de `enviar_resposta_logistica` | Épico F2c separado (efeito irreversível, requisitos próprios) |
| Alterar/reescrever o fluxo de decisão da F2 (fila, guardas, retenção) | Reuso — a infra existente é apenas estendida para os novos itens de ação |
| Aprovação em lote / regras de auto-aprovação | A decisão humana por item é o núcleo da história |
| Integrações de API em tempo real (TMS/ERP/WMS) | F3; as tools continuam operando sobre os dados importados do tenant |
| Alertas proativos / ações em background | F4 |
| Novos domínios além dos 3 especialistas existentes | Fora do épico |
| Estados da máquina, schema da tabela e nomes de função | São decisões de design (design.md/tasks.md), não desta story |

**Notas de planejamento** (não são decisões desta story):

- As dívidas técnicas conhecidas do épico (conforme ROADMAP F2b) são quitadas no
  épico; detalhes ficam para design.md/tasks.md.
- O teste de aceitação da F2 que trava o chat como read-only quebrará com esta
  mudança e será atualizado no épico (ver Edge Cases).

---

## User Stories

### P1: Ação proposta pelo copiloto vira item pendente — nada executa na hora

**User Story**: Como operador logístico, quero que toda ação que o copiloto
propõe nos domínios estoque, transporte e fornecedores apareça como item
aguardando aprovação — em vez de ser executada na hora —, para que nada seja
escrito nos meus dados sem uma decisão humana.

**Why P1**: é a ponte entre o copiloto e o HITL — sem captura da ação não existe
fila, decisão nem auditoria.

**Acceptance Criteria**:
1. WHEN um especialista precisa de uma ação de escrita/ação do inventário
   AD-010 THEN o sistema SHALL registrar a chamada como item pendente na fila
   HITL da empresa, **sem executar qualquer efeito de escrita**.
2. WHEN o loop ReAct do especialista executa THEN o sistema SHALL garantir que
   nenhuma tool de escrita produza efeito antes da aprovação (AD-002).
3. WHEN a chamada da ação é capturada THEN o item SHALL conter o domínio/tipo
   da ação, o alvo e os parâmetros suficientes para o aprovador entender
   exatamente o que mudaria.
4. WHEN o especialista devolve a resposta final THEN o sistema SHALL comunicar
   ao operador, no chat, que a ação foi proposta e aguarda decisão humana.
5. WHEN já existe item pendente equivalente (mesma empresa, mesmo tipo e mesmo
   alvo) THEN o sistema SHALL tratar a duplicata em vez de empilhar itens
   idênticos.
6. WHEN a ação é capturada THEN a resolução da empresa SHALL acontecer no
   servidor (contexto da sessão), nunca a partir de identificadores enviados
   pelo cliente.

**Independent Test**: operador pede uma ação via chat; confirmar que um item
pendente aparece na fila correta, que nenhum dado alvo foi alterado e que a
resposta do chat indica que a ação aguarda aprovação.

---

### P1: Aprovador decide as ações propostas na fila HITL

**User Story**: Como aprovador autorizado (admin ou gestor), quero ver na fila
de correções as ações propostas pelo copiloto — com o que cada uma altera e por
quê —, para aprovar ou rejeitar cada uma com justificativa de forma consciente.

**Why P1**: é o gate HITL reusado da F2, agora estendido às ações do copiloto —
sem decisão registrada não existe escrita.

**Acceptance Criteria**:
1. WHEN existe item de ação pendente THEN a fila SHALL exibi-lo agrupado por
   tipo/domínio, com alvo, mudança proposta e a justificativa da sugestão.
2. WHEN o aprovador autorizado aprova um item THEN o sistema SHALL registrar a
   decisão com usuário, papel e timestamp — e a escrita só ocorre **depois** da
   aprovação registrada.
3. WHEN o aprovador autorizado rejeita um item THEN o sistema SHALL exigir
   justificativa e registrar a decisão com usuário, papel e timestamp.
4. WHEN um usuário sem papel autorizado tenta aprovar ou rejeitar THEN o
   sistema SHALL negar (403) sem alterar o item.
5. WHEN um item já decidido recebe nova decisão THEN o sistema SHALL recusá-la,
   tratando o item como terminal.
6. WHEN um item de outra empresa é acessado THEN o sistema SHALL negar sem
   vazar a existência do recurso.

**Independent Test**: aprovar um item e rejeitar outro com justificativa; ver as
decisões registradas com autor, papel e timestamp; tentar decidir sem o papel
autorizado e re-decidir um item já decidido.

---

### P1: Executar a ação aprovada com trilha por empresa

**User Story**: Como admin da conta, quero que a ação aprovada seja executada
sobre os dados da minha empresa e que fique registrado quem aprovou, para
confiar que toda escrita foi deliberada e rastreável.

**Why P1**: aprovar sem aplicar não entrega valor; a trilha é a âncora de
confiança do copiloto que agora age.

**Acceptance Criteria**:
1. WHEN um item é aprovado THEN o sistema SHALL executar a ação sobre o alvo,
   restrito à empresa da sessão.
2. WHEN a execução é aplicada THEN o sistema SHALL registrar auditoria por
   empresa — evento do catálogo fechado contendo ação, alvo, aprovador e
   timestamp.
3. WHEN a execução falha THEN o sistema SHALL reverter qualquer efeito parcial
   (rollback), sinalizar o item como falhado e registrar a falha na trilha —
   sem escrita parcial.
4. WHEN o alvo foi alterado entre a captura da sugestão e a aprovação THEN o
   sistema SHALL detectar o conflito em vez de sobrescrever às cegas
   (comportamento anti-concurrent-write da F2).
5. WHEN a execução conclui (aplicada ou falhada) THEN o item SHALL sair da fila
   de pendentes e aparecer no histórico.
6. WHEN a auditoria de uma execução é registrada THEN o detalhe SHALL conter
   apenas os metadados necessários, sem PII desnecessária.

**Independent Test**: aprovar uma ação, confirmar o efeito no dado do tenant e a
entrada de auditoria com autor e timestamp; simular falha de execução e
confirmar que o dado permanece intacto; alterar o alvo entre captura e decisão e
confirmar o conflito detectado.

---

### P2: Consultar a trilha de ações do copiloto

**User Story**: Como gestor de logística, quero consultar o histórico das ações
propostas pelo copiloto e suas decisões, para auditar quem mandou fazer o quê,
quem aprovou e quando.

**Why P2**: agrega valor de conformidade, mas depende das histórias P1.

**Acceptance Criteria**:
1. WHEN o gestor consulta o histórico THEN o sistema SHALL listar os itens com
   origem (copiloto), tipo/domínio, alvo, decisão, autor da decisão e timestamp.
2. WHEN o gestor filtra por período THEN o sistema SHALL respeitar o filtro,
   sempre dentro da empresa.
3. WHEN não há ações no período THEN o sistema SHALL exibir estado vazio.
4. WHEN itens de outra empresa são consultados THEN o sistema SHALL nunca
   exibi-los.

**Independent Test**: propor duas ações via chat, decidir ambas e vê-las no
histórico com autores e timestamps, confirmando o isolamento por empresa.

---

## Edge Cases

- WHEN o especialista propõe a mesma ação mais de uma vez na mesma resposta
  THEN o sistema SHALL não criar itens idênticos duplicados.
- WHEN os parâmetros da ação apontam para registro inexistente ou de outra
  empresa THEN o sistema SHALL recusar a captura sem vazar a existência do
  recurso.
- WHEN o alvo da ação é alterado ou reimportado entre a captura e a decisão
  THEN o sistema SHALL detectar o conflito, sem escrita às cegas.
- WHEN dois aprovadores decidem o mesmo item em paralelo THEN apenas uma
  decisão SHALL prevalecer; a outra SHALL ser recusada.
- WHEN a execução aprovada falha no meio THEN rollback — nenhum efeito parcial
  fica visível.
- WHEN o alvo da ação deixa de existir antes da aprovação THEN o item SHALL ser
  encerrado sem escrita e com aviso.
- WHEN a sessão expira durante a decisão THEN o sistema SHALL redirecionar ao
  login sem aplicar qualquer escrita.
- WHEN itens decididos alcançam o prazo de retenção THEN a política de retenção
  da F2 se aplica (purga de itens decididos).
- WHEN a fila está vazia THEN o sistema SHALL exibir estado vazio claro.
- WHEN o teste de aceitação da F2 que trava o chat como read-only roda THEN ele
  quebra e SHALL ser atualizado: o contrato passa a ser "nenhuma escrita sem
  aprovação", e não mais "nenhuma tool de escrita presente no catálogo".

---

## Decisões do Checkpoint 1 (2026-12-07 — aprovadas pelo usuário)

1. **Catálogo final de tools** — **todas as 9 do AD-010**, incluindo a nova
   face de ação de `tratar_conformidade` (a checagem read-only permanece; a
   face de ação de regularização é nova).
2. **Semântica de materialização** — **definida por tool**: cada tool declara
   seu efeito de execução (mutação de dado, registro de evento operacional ou
   apenas trilha de auditoria). Detalhe por tool fica no design.md.
3. **Editabilidade dos parâmetros** — o aprovador **decide sobre os parâmetros
   como vieram**; não há edição prévia. Correção = rejeitar e pedir nova
   sugestão.
4. **Auto-aprovação** — quem pediu a ação no chat **pode aprová-la**, desde
   que tenha papel admin/gestor. Sem exigência de aprovador distinto.
5. **Sugestão repetida** — nova chamada idêntica sobre item pendente
   equivalente é **descartada** (idempotência; não atualiza nem empilha).
6. **REPL/CLI** — escopo é **só o copiloto web**. O REPL permanece com tools
   mock/read-only (dívida técnica registrada no ROADMAP, não quitada aqui).
7. **Feedback no chat** — o chat apenas informa "ação proposta, aguarda
   decisão humana"; o acompanhamento de status fica **só na fila**.

---

**Aprovada pelo usuário — seguir para spec-writer (Checkpoint 2 aguarda a spec).**
