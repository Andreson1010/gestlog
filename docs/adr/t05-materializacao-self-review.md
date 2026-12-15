# ADR: t05-materializacao (registro declarativo de materialização)

## 1. Contexto & Objetivo

Na F2, a fila de correções só recebia sugestões de completude, cuja aplicação era
um upsert de campo único — o executor sabia o que fazer olhando para o próprio
item. A F2b muda isso: o copiloto passa a **propor ações** nomeadas
(`gerenciar_inventario`, `organizar_envio`, `regularizar_fornecedor`, …) e a
decisão 2 da spec exige que a semântica de materialização seja **declarada por
tool** — classe de efeito, campos que a mutação pode tocar e roteiro de execução.
Sem essa fonte única, cada consumidor da F2b (captura da T9, executor da T13,
fábricas de tools das T6–T8, tela da T14) teria que reimplementar a própria
tabela de verdade, e qualquer divergência significaria, por exemplo, uma captura
aceitando parâmetros que o executor depois não sabe aplicar — ou um snapshot de
conflito calculado sobre campos diferentes dos que a ação realmente sobrescreve.

O objetivo da T5 (`correcoes/materiaizacao.py`) é criar exatamente essa fonte
única: o `ClasseEfeito` (`Literal` de três classes), o `DeclaracaoTool` (frozen
dataclass) e o `CATALOGO_ACAO` com as 9 declarações que batem, linha a linha, com
a tabela "Regras por domínio" do design e com a tabela da decisão 2 da spec. O
desafio arquitetural central não é digitar nove linhas — é escolher **as formas
de representação** (exceção, string, tuple, Literal) que deixem o módulo dependência-zero
e cada trade-off consciente.

## 2. Decisões de Arquitetura

**1. `FerramentaDesconhecida` é subclasse de `KeyError` — erro de domínio sem
quebrar o contrato do lookup.**

O design (componente 1) prescreve literalmente "`declaracao(ferramenta)` (
`KeyError` → ferramenta fora do catálogo)". A implementação materializa isso como
`class FerramentaDesconhecida(KeyError)` com mensagem acionável e atributo
`.ferramenta`, relançada com `raise ... from erro` (causa preservada para
diagnóstico). A herança tem dois efeitos práticos: os consumidores da F2b podem
capturar o erro **específico** (`except FerramentaDesconhecida` na captura da T9,
para devolver ao modelo a ToolMessage neutra sem vazar existência) e, ao mesmo
tempo, qualquer código que trate a `declaracao()` como um acesso a dicionário
(`except KeyError`) continua funcionando — incluindo o caso de erro que
atravessa camadas e só é pego lá em cima. A alternativa de `ValueError` solto
quebraria esse duplo contrato e a letra do design; a alternativa de relançar
`KeyError` puro deixaria a captura distinguindo erros pela string da mensagem, o
caminho frágil clássico.

**2. `executor` é string declarativa — o módulo de declaração não pode puxar
execução para dentro de si.**

Cada declaração carrega o roteiro de aplicação como texto (`"StockRepository.upsert"`,
`"TransportRepository.upsert"`, `"SupplierRepository.upsert"` ou
`"evento_operacional"`), e não uma callable. O motivo é a dependência declarada
do componente 1: "nada (dados declarativos)". Referenciar funções exigiria
importar `repositories/catalog.py` (e, com ele, os modelos ORM) num módulo que a
captura e o grafo consultam — acoplamento que transforma a declaração em código
executável no momento do import e cria o risco de ciclo quando a fábrica de
tools (agents) e o executor (correcoes) precisarem ambos da declaração. Com
string, o módulo continua importável por qualquer camada sem arrastar SQLAlchemy,
a T13 recebe o roteiro como dado a despachar (o `match` mais óbvio fica no
executor, onde a decisão de execução pertence), e o teste
`test_executor_eh_upsert_ou_evento_operacional` trava os 9 valores contra a
tabela do design. O custo é que o compilador não valida a string — mitigado pelo
teste parametrizado que a ancora no design, exatamente o papel desta T5.

**3. `CATALOGO_ACAO` é `tuple` (ordem canônica) e o lookup vem de um dict privado
derivado — duas estruturas, cada uma com um trabalho.**

O design prescreve `tuple[DeclaracaoTool, ...]` e a implementação honra isso: a
ordem do tuple é a ordem da tabela do design (1–9), o que torna o catálogo
legível em diff e dá aos consumidores que iteram (telas da T14, testes de
contrato) uma ordem estável e canônica. Em paralelo, `_DECLARACOES: dict[str,
DeclaracaoTool]` é derivado do tuple na inicialização do módulo — lookup O(1)
para `declaracao()` sem que a estrutura pública exposta seja mutável. Um `dict`
público direto abriria duas portas indesejadas: mutação em runtime
(`CATALOGO_ACAO["x"] = ...` por qualquer camada, silenciosamente) e ordem
"incidental" de inserção promovida a contrato. O tuple imutável + dict privado
derivado dá as duas propriedades ao mesmo tempo, e o teste
`test_catalogo_nao_tem_ferramenta_repetida` garante que o dict derivado não
silencia colisão de chaves.

**4. `alvo`/`chave_alvo` entram na dataclass além da lista mínima do design —
a tabela manda mais que a interface.**

O componente 1 lista cinco campos (`ferramenta, dominio, classe, campos_alvo,
executor`), mas a tabela "Regras por domínio" declara, por tool, o **registro
alvo e sua chave natural** (`StockItem`/`sku`, `TransportRecord`/`codigo_rastreio`,
`Supplier`/`fornecedor_id`) — e o "What" da T5 em tasks.md pede explicitamente a
"chave natural do alvo". A `DeclaracaoTool` carrega os dois (`alvo: str`,
`chave_alvo: str | None`), porque é essa dupla que a captura da T9 usará para
resolver o alvo pelo `empresa_id` da sessão (E2/F2B-20) e o executor da T13 para
re-resolver na aprovação. Para as tools de `evento_operacional` — que o design
chama de "empresa/alvo opcional" — a representação escolhida é `alvo="empresa"`,
`chave_alvo=None`, `campos_alvo=()`: não existe registro de catálogo a
sobrescrever, o que codifica por estrutura a regra do design de que "o conflito
não se aplica" nessas tools (nada a computar snapshot), sem flag booleana extra
que duplicaria a informação.

**5. `ClasseEfeito` inclui `"so_trilha"` embora nenhuma das 9 a use — o tipo
cobra o contrato da spec, não o estado atual do catálogo.**

O Literal tem três valores porque a decisão 2 da spec define **três** classes de
materialização (Mutação de dado / Evento operacional / Só trilha) — não porque o
catálogo atual use as três. A terceira pertence naturalmente ao horizonte F2c
(`enviar_resposta_logistica`, fora do catálogo de ação deste épico); se o Literal
fosse amputado ao que a F2b usa, a chegada da F2c mudaria um tipo público do
módulo de declaração e todos os consumers de tipagem. Manter o valor é o custo
zero de alinhar o tipo à spec — e o risco de uso indevido ("qual tool pode
carregar essa classe?") fica **assertado em teste**:
`test_nenhuma_declaracao_usa_classe_so_trilha` afirma que o conjunto de classes
em `CATALOGO_ACAO` é subconjunto de `{"mutacao", "evento_operacional"}`. Ou seja:
o tipo admite o valor, o catálogo documenta que nenhuma das 9 o exerce, e a
fronteira F2c fica em teste — a tripla exata que o design quer ("Nenhuma das 9
inclui efeito externo").

**6. A suíte cobre cada coluna da tabela em um teste parametrizado próprio —
asserção ancorada em dado, um conceito por teste.**

Quatro testes parametrizados (9 casos cada, sem loops manuais) travam
independentemente `dominio+classe`, `alvo+chave_alvo`, `campos_alvo` e `executor`
— se a T6 trocar um campo por engano, o teste que falha nomeia exatamente a
coluna violada, sem exigir leitura de asserção composta. Ao redor deles, testes
unitários de conceito: cardinalidade do catálogo (9), unicidade de nomes,
imutabilidade da dataclass frozen (`pytest.raises((AttributeError, TypeError))` —
`FrozenInstanceError` é subclasse de `AttributeError`), erro de domínio com
mensagem e atributo `.ferramenta`, a subclasse de `KeyError` e a fronteira F2c.
Nenhum teste toca rede, banco ou Ollama — o módulo é dado puro e a suíte é
correspondentemente pura.

## 3. Concessões e Escolhas Práticas (Trade-offs)

* **`executor` como string não validada pelo compilador.** A segurança de tipos
  seria maior com `Literal["StockRepository.upsert", ...]` ou Enum, mas isso
  centralizaria no módulo declarativo o conhecimento de cada upsert existente e
  criaria ordem de import rígida com `repositories/`. O teste parametrizado
  cumpre o papel de validação (os 9 valores estão travados na tabela do design);
  se a F2c adicionar executor novo, o teste quebra primeiro — rede de proteção
  barata e visível.
* **Duplicação estrutural entre `CATALOGO_ACAO` (tuple) e `_DECLARACOES` (dict).**
  A mesma informação vive em duas estruturas; o dict é derivado do tuple em uma
  linha e nunca editado à mão, e o teste de unicidade de nomes garante que a
  derivação não descarta declaração por colisão. A alternativa — um único dict
  público — reabriria o problema de mutabilidade descrito na decisão 3.
* **`campos_alvo=()` para evento operacional carrega dupla semântica.** Para
  essas tools o tuple vazio significa "não há mutação" e, ao mesmo tempo, "não há
  snapshot de conflito a computar". As duas leituras são consequência uma da
  outra (sem campos a sobrescrever, nada a fotografar), então a economia de um
  campo booleano não compra ambiguidade real; a captura da T9 brancha em
  `d.classe == "evento_operacional"` quando precisar da segunda leitura.
* **`# type: ignore[misc]` no teste de imutabilidade.** O teste precisa
  violar o contrato de frozen dataclass para provar que ele existe — o mypy
  aponta a violação (corretamente) e a diretiva suprime exatamente essa linha.
  Uma tentativa de eliminá-lo via `setattr` foi revertida neste self-review: o
  ruff B010 recusa `setattr` com atributo constante, então a atribuição direta +
  diretiva é a única forma que passa nos dois linters (registrado em L-070).
* **`alvo="empresa"` como sentinela nomeada.** A string `"empresa"` não é um
  modelo do catálogo (`StockItem`/`TransportRecord`/`Supplier`) — é o marcador de
  "sem registro alvo". A alternativa (`alvo: str | None`) tornaria o campo
  opcional e empurraria a checagem de nulidade para cada consumidor; a sentinela
  mantém `alvo` sempre preenchido e a leitura "alvo é sempre um escopo, a chave
  que pode faltar" simples.

## 4. O que vem a seguir (Roadmap Imediato)

* **T6–T8 (fábricas de tools de ação, parallel-safe):** cada tool de ação será
  construída carregando sua `DeclaracaoTool` deste catálogo + a callable de
  captura injetada — o wrapper do design é "o único tipo reconhecido como de
  ação", e é o catálogo que dá ao wrapper o conteúdo a validar.
* **T9 (serviço de captura `correcoes/captura.py`):** primeiro consumidor —
  resolve a declaração (ferramenta fora do catálogo → `FerramentaDesconhecida`),
  valida `parametros` contra `campos_alvo` e usa `alvo`/`chave_alvo` para
  resolver o registro pelo `empresa_id` da sessão.
* **T13 (executor de ações aprovadas):** despacha pela `classe` (`mutacao` →
  upsert com campos declarados; `evento_operacional` → evento no catálogo
  fechado; `so_trilha` → nenhum efeito além da trilha) e recomputa o snapshot dos
  `campos_alvo` para o conflito C4/E3.
* **T14 (fila e histórico web):** exibe ferramenta/alvo/parâmetros do item — o
  `alvo` e a `chave_alvo` desta T5 são o vocabulário que a tela mostra ao
  aprovador.

## 5. Validação de Qualidade e Segurança

* **Garantias de negócio/privacidade:** o módulo é dado declarativo — não executa
  nada, não escreve em nada, não contém segredo nem PII. A fronteira F2c
  ("nenhuma declaração inclui efeito externo") está assertada em teste
  (`test_fronteira_f2c_nenhuma_declaracao_de_envio_externo`), e a classe
  `"so_trilha"` existe no tipo mas é comprovadamente não usada pelas 9 —
  nenhuma tool declarada aqui executa efeito fora do tenant.
* **Cobertura e testes automatizados (re-rodados neste self-review, via WSL):**
  `uv run pytest tests/correcoes/test_materiaizacao.py --no-cov -q` → **43
  passed** (36 casos parametrizados nas 4 dimensões + 7 testes de conceito), sem
  rede. Os 9 nomes, domínios, classes, alvos, chaves naturais, `campos_alvo` e
  executores batem item a item com a tabela "Regras por domínio" do design
  (6 `mutacao`, 3 `evento_operacional`).
* **Padrões de qualidade:** `uv run ruff check src/gestlog/correcoes/
  materiaizacao.py tests/correcoes/test_materiaizacao.py` → *All checks passed!*;
  `uv run black --check` → *2 files would be left unchanged*; teto de 50 linhas
  por função verificado por AST (máx. 6 linhas) e teto de 800 linhas por arquivo
  (136/147). Docstrings em português, `from __future__ import annotations`,
  zero comentários fora de docstrings (exceto a diretiva de tooling justificada
  acima) e logger não aplicável (módulo de dados, sem efeito colateral).
