# ADR: board-github-projects-kanban

## 1. Contexto & Objetivo

O gestlog é executado por uma equipe de um humano e agentes. O planejamento já vive
versionado no repositório (`docs/specs/features/<slug>/{story,spec,design,tasks}.md`,
docs-as-code, AD-011) e a execução segue o fluxo AD-016: branch curta por task,
um PR por task, CI verde e code review antes do squash-merge. O que faltava era a
**visão de gestão** — o papel que em times maiores cabe ao PO com uma ferramenta
como o Jira: ver as tasks do épico andando em um quadro (backlog → em progresso →
feito), priorizar e detectar gargalo sem abrir o repositório.

Avaliou-se o Jira via MCP oficial da Atlassian (`mcp.atlassian.com/v2/mcp`) e o
GitHub Projects via MCP oficial do GitHub (`api.githubcopilot.com/mcp/`,
toolsets `projects`/`issues`/`pull_requests`). A decisão adota **GitHub Projects**
(quadro `gestlog` no owner `Andreson1010`).

## 2. Decisões de Arquitetura

**1. O repositório continua sendo o único sistema de registro; o quadro é visão.**
No Jira, o ticket é o objeto central e o estado do trabalho migra para dentro do
Atlassian — um segundo sistema de registro a manter em sincronia com o repo, o
mesmo antipadrão que o docs-as-code (AD-011) eliminou. No GitHub Projects, o
board apenas **projeta** itens que já existem: cada task do `tasks.md` vira uma
issue do repositório, o PR que a implementa cita a issue no corpo
(`Fixes #<número>`), e o merge fecha a issue — o cartão reflete o estado sem
nenhuma escrita duplicada. A fonte de verdade permanece `tasks.md` + issues
versionadas no GitHub; apagar o quadro não perde informação.

**2. Integração no pipeline existente, sem nova cerimônia.**
Dois pontos de encaixe, um em cada skill: (a) na `feature-factory`, após a
aprovação do spec (Checkpoint 2), o orchestrator cria uma issue por task do
`tasks.md` com label do épico (`feat/<slug>`) e as adiciona ao quadro na coluna
"Pronto"; (b) na `ship-feature`, o passo de abrir PR passa a linkar a issue da
task no corpo (`Fixes #<número>`) e, após o squash-merge, o cartão vai para
"Feito". O agente opera o quadro pelo MCP do GitHub (toolset `projects`) ou pelo
`gh project` no terminal; a visualização é o app do GitHub Projects no navegador.

**3. Credenciais com escopo mínimo.**
A operação de quadro exige o escopo `project,read:project` no token do `gh`
(`gh auth refresh -s project,read:project`). O MCP remoto usa OAuth do próprio
GitHub sem token persistido no repositório; nada novo entra em `.env`.

## 3. Concessões e Escolhas Práticas (Trade-offs)

* **Duplicação controlada checkbox ↔ issue:** o `tasks.md` continua com os
  checkboxes (gates L-044/45 dependem dele) e a issue acompanha o status. A
  regra anti-drift é simples: a issue é movida no merge do PR; o checkbox só
  vira `[x]` no mesmo PR que fecha a issue.
* **Quadro criado no owner, não na org:** execução solo, sem organização
  GitHub; migração para org é arrasto de projeto, não trabalho novo.
* **Sem sprints/velocity:** o roadmap é por fases sem datas (AD-006) e os
  indicadores de adoção/aceitação já são KPIs do próprio produto; iterar
  cerimônia de sprint adicionaria processo sem consumidor.

## 4. O que vem a seguir (Roadmap Imediato)

* **Setup one-time:** habilitar no quadro o workflow nativo "Item closed →
  Done" e as colunas `Backlog | Pronto | Em progresso | Em review | Feito`.
* **Próximo épico:** ao aprovar o spec, as issues nascem do `tasks.md` e o
  quadro passa a ser a visão de gestão do épico do início ao fim.

## 5. Validação de Qualidade e Segurança

* **Garantias de Negócio/Privacidade:** nenhum dado do produto sai do
  repositório; o quadro contém apenas títulos/números de task do planejamento.
* **Cobertura e Testes Automatizados:** mudança de processo/ferramenta — sem
  código executável; gates existentes (`black --check`, `ruff check`, `pytest`)
  permanecem como árbitros do código.
* **Padrões de Qualidade:** skills `ship-feature` e `feature-factory`
  atualizadas neste commit; ADR conforme `write-fluid-hybrid-adr`.
