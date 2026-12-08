# ADR: f2b-t03-mock-tools-repl

## 1. Contexto & Objetivo

Desde a F1, cada módulo de domínio (`tools/{inventory,transport,suppliers}.py`)
carrega um `TOOLS` de dados mockados e determinísticos — o "andaime" que permite
ao grafo funcionar sem TMS/ERP/WMS. Esse `TOOLS` é o **fallback padrão** dos nós
especialistas: `build_inventory_node(model)` sem o parâmetro `tools` amarra os
mocks, e é exatamente o que o REPL (`cli.py`) usa, porque `build_graph` é
chamado sem `specialist_tools`. Enquanto o produto era só leitura/análise, isso
era inofensivo.

A F2 mudou o jogo: escrita no catálogo do tenant só existe **depois de decisão
humana registrada** (`/correcoes`, guardas de papel, auditoria — AD-002). E a
F2b vai amarrar as **9 tools de ação do AD-010** ao grafo do copiloto web, via
fábricas por tenant (T6–T8). O risco que motivou a T3 é silencioso e de médio
prazo: durante a implementação das fábricas, alguém adiciona por conveniência
um mock de `gerenciar_inventario` ao `TOOLS` de `inventory.py` — e o REPL,
sem ninguém perceber, ganha um caminho de escrita que viola a decisão 6 do
Checkpoint 1 (REPL permanece mock/read-only) e o requisito F2B-26. Docstring
não impede isso; documentação rot, contrato não.

O objetivo da T3 é transformar essa exclusividade em **contrato executável**:
os `TOOLS` dos três módulos ficam dentro de um conjunto read-only fixado, e
**nenhum** nome das 9 tools de ação aparece neles — verificado a cada
execução da suíte, não pela memória de quem revisa.

## 2. Decisões de Arquitetura

**1. Contrato é teste, docstring é sinalização — os dois juntos, cada um no
seu papel.**

Os quatro arquivos (`tools/{inventory,transport,suppliers}.py` e
`tools/__init__.py`) tiveram apenas a docstring atualizada para citar a
decisão 6/F2B-26 e o destino exclusivo dos mocks no REPL. Nenhum corpo de
função, lista de export ou constante mudou — AGENTS.md prescreve "troque os
corpos, não a estrutura", e a estrutura dos mocks é a que a F1/ T17 (Copilot
Service da F1) já consome. A docstring aponta **por que** o `TOOLS` existe e
para onde ele NÃO pode crescer; a garantia de verdade, porém, vive em
`tests/test_tools.py::test_contrato_mock_tools_sem_tool_de_acao`, que afirma,
para cada domínio (estoque, transporte, fornecedores e a tool comum), que os
nomes são subconjunto de `READ_ONLY_MOCK` e disjuntos de `TOOLS_ACAO_AD010`.
Quem abrir `inventory.py` lê a regra; quem a violar quebra o build.

**2. As 9 tools de ação ficam fixadas por nome canônico no próprio teste
(`TOOLS_ACAO_AD010`) — não importadas de módulo que ainda não existe.**

O conjunto espelha a tabela do `spec.md` (linhas 204-212): 8 nomes canônicos
do AD-010 (`gerenciar_inventario`, `gerenciar_qualidade`, `escalar_operacoes`,
`organizar_envio`, `coordenar_operacoes`, `gerenciar_manuseio_especial`,
`processar_devolucoes`, `gerenciar_disrupcoes`) mais `regularizar_fornecedor`
— o nome canônico da face de ação de `tratar_conformidade`, conforme
`design.md` (linhas 154 e 274). A alternativa era importar o catálogo da T5
(`correcoes/materiaizacao.py::CATALOGO_ACAO`), mas T3 está na Phase 1 e
`Depends on: None` — importar de um módulo da Phase 2 inverteria a ordem de
execução e acoplaria um teste de contrato dos mocks à camada `correcoes/`
(que é libs/domínio e ainda não existe). O literal no teste é um **snapshot
de contrato**: nome a nome conferido contra o spec, e a duplicação é
temporária e consciente (ver trade-offs).

**3. `READ_ONLY_MOCK` é o universo flat dos mocks — incluindo a tool comum.**

O conjunto reúne os 9 nomes mockados dos três domínios mais
`enviar_resposta_logistica` (`COMMON_TOOLS`), que compõe a resposta final mas
não envia nada externamente (o envio externo é a fronteira da F2c, fora do
escopo do épico). Incluir a tool comum no `por_dominio` do teste ("comum":
`COMMON_TOOLS`) fecha a conta: todo nome que pode chegar ao REPL está
coberto pelo mesmo contrato, sem regra especial para o comum.

**4. (Ajuste do self-review) A asserção de completude impede a constante de
universo ficar obsoleta.**

O contrato original afirmava apenas `⊆` — o teste ficaria verde se uma tool
mock fosse **removida** dos módulos, deixando `READ_ONLY_MOCK` com nome morto
e o contrato frouxo sem sinal. O self-review acrescentou o acumulador
`uniao` e a asserção final `uniao == READ_ONLY_MOCK`: a união dos conjuntos
testados tem que ser **exatamente** o universo declarado. O custo é que uma
tool read-only nova força a atualização da constante — que é precisamente o
comportamento desejado (falha alta e obrigatória, não silenciosa). A lição
L-070 registra o padrão.

## 3. Concessões e Escolhas Práticas (Trade-offs)

* **Conjuntos de nomes duplicados entre `tests/acceptance/f2_suporte.py` e
  `tests/test_tools.py`.** O suporte de aceitação define `TOOLS_ESTOQUE`/
  `TOOLS_TRANSPORTE`/`TOOLS_FORNECEDORES` (por domínio, cada uma incluindo
  `enviar_resposta_logistica` — o que o nó **amarra**); o teste de contrato
  define `READ_ONLY_MOCK` (universo flat — o que o mock **contém**). As
  granularidades são diferentes e o import entre pacotes de teste é frágil
  (caminho relativo do pytest). A consistência foi verificada item a item:
  `READ_ONLY_MOCK` é exatamente a união das três de `f2_suporte` — nenhuma
  divergência de conjunto, sem duplicação desnecessária.
* **`TOOLS_ACAO_AD010` duplica provisoriamente o catálogo que a T5
  materializará.** Quando `correcoes/materiaizacao.py` existir, o teste pode
  re-apontar para a fonte canônica — ou permanecer como pin do contrato do
  REPL, desacoplado da camada de materialização. A decisão é de baixo custo
  agora e reversível sem quebrar nada: o conjunto tem 9 elementos literais,
  trivial de reconciliar.
* **A docstring mantém a referência "(T17)" ao Copilot Service.** T17 é a
  task da F1 que construiu o serviço (`f1-mvp/tasks.md:243`) — referência
  pré-existente e historicamente correta, distinta da T11 da F2b (que passará
  a incluir as tools de ação em `tools_por_dominio()`). Não alterada: mudar
  o número sem reescrever o contexto apenas trocaria uma ambiguidade por
  outra.
* **Dívida herdada reconhecida e NÃO quitada aqui.** O AST apontou
  `build_inventory_tools` (~96 linhas) e `build_supplier_tools` (~67 linhas)
  acima do teto de 50 — mas ambas são pré-existentes, já registradas em
  `docs/adr/t15-supplier-tools-self-review.md`, e o "Where" da T3 autoriza
  apenas "docstrings/export apenas". Quitá-las aqui misturaria reestruturação
  de fábrica (risco para toda a cadeia F1/F2) com um contrato de docstring +
  teste; merece task própria de refactor.

## 4. O que vem a seguir (Roadmap Imediato)

* **T4 (registro da constraint de `conversation`):** fechamento documental da
  Phase 1 — nenhum código, a dívida já estava quitada em modelo+migração.
* **T5 (`correcoes/materiaizacao.py`):** materializa as 9 declarações do
  catálogo; é onde `TOOLS_ACAO_AD010` encontra sua fonte canônica (re-aponte
  ou mantenha como pin do REPL, a critério do review da T5).
* **T6–T8 (fábricas de tools de ação por domínio):** este contrato é o guard
  que impede o "atalho" de mock durante a implementação — cada fábrica nova
  deve manter `TOOLS` intocado e nascer testada contra o repo fake.
* **T11 (CopilotService com tools de ação):** REPL e `build_graph` sem tools
  de ação por padrão passa a ser pré-condição verificada por este teste — o
  fallback read-only é o default que a web NÃO usa (injeta as fábricas).

## 5. Validação de Qualidade e Segurança

* **Garantias de negócio/privacidade:** o REPL é provado read-only — nenhum
  nome das 9 tools de ação pode entrar nos mocks sem quebrar a suíte
  (AD-002/decisão 6/F2B-26). Nenhuma mudança de comportamento em produção:
  apenas docstrings e um teste novo — risco de regressão funcional zero.
* **Cobertura e testes automatizados (re-rodados neste self-review, via
  WSL2):** `uv run pytest tests/test_tools.py --no-cov -q` → **22 passed**
  (após o ajuste de completude); combinado `tests/test_tools.py tests/agents
  tests/acceptance` → **174 passed**; suíte completa 695 passed com
  cobertura de 99,08% (gate do builder, confirmado antes do ajuste).
* **Padrões de qualidade:** `uv run black --check src/gestlog/tools/
  tests/test_tools.py` → *6 files would be left unchanged*; `uv run ruff
  check src/ tests/` → *All checks passed*; AST — a nova função de teste tem
  14 linhas (teto 50) e `tests/test_tools.py` tem 463 linhas (teto 800); os
  únicos excessos do AST são as fábricas pré-existentes (dívida documentada
  no ADR t15), fora do escopo desta task. Nada commitado — o diff fica no
  working copy para o PR contra `feat/f2b-tools-escrita`.
