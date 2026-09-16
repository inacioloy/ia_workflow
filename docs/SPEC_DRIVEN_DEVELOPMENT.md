# Spec-Driven Development — fluxo, artefatos e comparação com o `iaw`

> Investigação sobre o melhor fluxo para desenvolver uma feature seguindo
> **Spec-Driven Development (SDD)**, quais artefatos usar em cada etapa, se
> RFCs devem viver por projeto ou por feature, e como o `AGENTS.md` se encaixa
> (ou não) no que o `ia_workflow` já faz. Fontes citadas ao longo do texto.

---

## 1. O que é SDD e por que importa

**Spec-Driven Development** é a prática de tratar a especificação — não o
código — como a fonte da verdade: primeiro se escreve *o quê* e *por quê* de
forma estruturada, depois um plano técnico, depois uma lista de tarefas, e só
então se implementa. A ideia central (do próprio manifesto do GitHub Spec Kit):
a especificação é um **contrato executável** que orienta a IA a gerar, testar
e validar código — não um documento que se escreve depois e esquece.
([GitHub Blog](https://github.blog/ai-and-ml/generative-ai/spec-driven-development-with-ai-get-started-with-a-new-open-source-toolkit/), [spec-driven.md](https://github.com/github/spec-kit/blob/main/spec-driven.md))

Isso importa especialmente com agentes de IA no loop: sem uma especificação
estruturada, o agente "adivinha" requisitos e arquitetura a partir de um
prompt solto — o que os criadores do Spec Kit chamam de *vibe coding*. Com uma
spec formal + gates, o agente tem menos espaço para alucinar decisões e mais
contexto acumulado a cada etapa. Duas referências de peso convergem no mesmo
formato, cada uma com seu nome para as fases:

| Ferramenta | Fases | Arquivos gerados |
|---|---|---|
| **GitHub Spec Kit** ([repo](https://github.com/github/spec-kit), [docs](https://github.github.com/spec-kit/)) | `constitution` → `specify` → `clarify` → `plan` → `tasks` → `analyze` → `implement` | `memory/constitution.md`, `specs/<NNN-feature>/{spec.md, plan.md, data-model.md, contracts/, research.md, quickstart.md, tasks.md}` |
| **Amazon Kiro** ([docs](https://kiro.dev/docs/specs/), [blog](https://kiro.dev/blog/kiro-and-the-future-of-software-development/)) | Requirements → Design → Tasks | `requirements.md` (user stories + critérios em notação EARS), `design.md` (arquitetura, diagramas), `tasks.md` |

Ambos chegam ao mesmo esqueleto: **spec/requisitos → plano técnico →
lista de tarefas → implementação**, com pontos de checagem entre cada etapa.

---

## 2. Fluxo recomendado

Combinando as duas referências acima com práticas mais antigas e já
consolidadas (RFCs, ADRs, design docs), o fluxo recomendado para uma feature
tem 5 etapas, cada uma com um **gate** (humano ou automatizado) antes de
avançar:

```
0. Princípios do projeto (uma vez, não por feature)
   "constitution" / stack.md — regras não-negociáveis, já existe no iaw

1. SPECIFY — o quê e por quê
   Descrição da feature em linguagem natural → spec.md estruturado
   (user stories + critérios de aceite). Gate: humano revisa/aprova a spec.

2. CLARIFY (opcional, mas recomendado antes de planejar)
   Marca pontos ambíguos como [NEEDS CLARIFICATION] e resolve com perguntas
   objetivas ANTES de codar — evita que a IA assuma algo plausível e errado.

3. PLAN — como, tecnicamente
   Tradução da spec em decisões técnicas: arquitetura, modelo de dados,
   contratos de API, riscos. Se a decisão for relevante o bastante para durar
   além da feature, vira um ADR (seção 4). Gate: humano aprova o plano.

4. TASKS — quebra em passos pequenos e testáveis
   Lista ordenada de tarefas, idealmente já indicando o que pode rodar em
   paralelo. Cada task deve ser pequena o bastante pra revisar em poucos
   minutos.

5. IMPLEMENT — código, com testes primeiro
   A IA (ou o dev) implementa task por task. Todas as três fontes (Spec Kit,
   Kiro, e a prática TDD que o iaw já adota via skill `backend_tdd`)
   concordam: testes antes do código, não depois.
```

Gates automatizados (o Spec Kit chama de "Article Gates") valem a pena
mesmo fora do Spec Kit: checagens simples tipo "essa mudança precisa mesmo de
3 módulos novos ou dá pra simplificar?" ou "existe teste de contrato antes de
implementar a integração?" — aplicadas na etapa de *plan*, antes de gastar
tempo de IA codando.

---

## 3. Artefatos por etapa

| Etapa | Artefato | Obrigatório? | Onde vive |
|---|---|:---:|---|
| Princípios do projeto | Constitution / stack rules | Sim (uma vez) | Raiz do projeto, versionado |
| Specify | `spec.md` (ou issue estruturada) — user stories + critérios de aceite | Sim | Por feature |
| Clarify | Lista de perguntas resolvidas (pode ser seção do próprio spec.md) | Não | Por feature |
| Plan | `plan.md` — arquitetura, decisões técnicas | Sim | Por feature |
| Plan (decisão duradoura) | ADR — Architecture Decision Record | Só quando a decisão importa além da feature | Centralizado no projeto |
| Plan (mudança de larga escala) | RFC | Só quando afeta múltiplas features/times | Ver seção 4 |
| Tasks | `tasks.md` — lista de passos pequenos, com paralelismo marcado | Sim | Por feature |
| Implement | Código + testes (contract → integration → e2e → unit) | Sim | Repo |
| Contexto pro agente de IA | `AGENTS.md` | Recomendado | Raiz do projeto (+ nested opcional) |

---

## 4. RFCs: por projeto ou por feature?

A pesquisa não mostrou uma resposta universal — **o padrão dominante é RFC
por projeto** (um diretório centralizado, não uma pasta por feature), mas o
motivo por trás disso importa mais que a regra:

- **Rust** mantém todas as RFCs aceitas num único diretório `text/` do repo
  `rust-lang/rfcs`, numeradas sequencialmente (`0000-template.md` →
  `NNNN-nome-descritivo.md`). Uma RFC nasce como PR nesse repo; quando aceita
  (merge), ganha o número da PR. ([Rust RFC Book](https://rust-lang.github.io/rfcs/0002-rfc-process.html), [rust-lang/rfcs](https://github.com/rust-lang/rfcs))
- **ADRs** seguem a mesma lógica: a convenção popularizada por Michael Nygard
  e formalizada pelo `adr-tools` é um `docs/adr/` centralizado no repo, um
  arquivo por decisão, numerado (`0001-nome-da-decisao.md`). Existe uma
  exceção documentada — decisões *cross-cutting* (que afetam vários projetos)
  ficam num repo/pasta centralizada separada, enquanto decisões específicas
  de um projeto ficam no `docs/adr/` daquele projeto — mas mesmo essa exceção
  é "centralizado por escopo", não "uma pasta por feature".
  ([adr.github.io](https://adr.github.io/))
- Já o **GitHub Spec Kit** usa uma pasta **por feature** (`specs/003-chat-system/`)
  — mas repare que ali o artefato não é um "RFC" no sentido clássico
  (decisão de arquitetura que precisa ser encontrável depois), é a
  **especificação de trabalho em andamento** daquela feature específica,
  gerada e consumida dentro do ciclo de vida dela.

**Recomendação — e por quê:**

| Artefato | Por projeto ou por feature? | Motivo |
|---|---|---|
| **RFC / ADR** (decisão de arquitetura que precisa ser encontrada meses depois — "por que escolhemos X e não Y") | **Por projeto**, centralizado (`docs/adr/` ou `docs/rfcs/`, numerado) | Você não lembra em qual feature uma decisão foi tomada, mas lembra que "alguma vez decidimos algo sobre autenticação" — busca por assunto só funciona centralizado. Também sobrevive à feature ser descontinuada. |
| **Spec/plano de trabalho da feature** (o que essa tarefa específica vai fazer) | **Por feature**, efêmero ou arquivado junto da feature | É naturalmente escopado — não faz sentido "buscar" depois fora do contexto da própria feature/branch/issue. |

Ou seja: **as duas coisas coexistem e não competem** — RFC/ADR é para
decisões que precisam ser *achadas depois por assunto*; spec de feature é
para *acompanhar o trabalho enquanto ele acontece*. Para um repositório
pequeno mantido por um dev/time pequeno (o caso do `ia_workflow`), a
recomendação prática é:

- Um `docs/adr/` (ou `docs/rfcs/`) centralizado e numerado, só para decisões
  que vão durar além da feature atual (trocar de banco, mudar de engine de
  IA padrão, redesenhar autenticação). Não é preciso processo pesado de
  aprovação — um arquivo markdown com "Contexto / Decisão / Consequências" já
  resolve 90% do valor.
- A spec/plano de cada feature continua vivendo perto da feature (é
  essencialmente o que `.iaw_workspace/` já faz — ver seção 6), sem precisar
  virar um "RFC" formal.

---

## 5. `AGENTS.md` — o que é e como se encaixa no `.iaw/`

`AGENTS.md` é um padrão aberto (nasceu em agosto de 2025, de uma colaboração
entre OpenAI/Codex, Amp, Google/Jules, Cursor e Factory; hoje é mantido pela
Linux Foundation e tem adoção em mais de 60 mil repositórios) para dar a
**agentes de IA de código** o contexto que um humano já tira do README: como
buildar, como rodar os testes, convenções de estilo que fogem do padrão,
restrições de arquitetura, e o que o agente **nunca** deve tocar.
([agents.md](https://agents.md/), [agentsmd/agents.md](https://github.com/agentsmd/agents.md))

Pontos relevantes:

- É markdown puro, sem frontmatter obrigatório, sem seções fixas. A
  recomendação é **menos de 150 linhas** (30–50 para repos pequenos) — é um
  guia rápido, não uma enciclopédia.
- Vive na **raiz do repositório**; em monorepos, agentes usam o
  `AGENTS.md` mais próximo do arquivo em que estão trabalhando (o mais
  aninhado vence) — então dá pra ter um `AGENTS.md` geral e outros
  específicos por subprojeto, se fizer sentido.
- É **agnóstico de ferramenta**: convive com configs específicas de cada
  agente (`.aider.conf.yml`, `.gemini/settings.json`, etc.) — ele é o "README
  universal", elas continuam existindo para o que é específico de cada
  ferramenta.

### `AGENTS.md` vs. o que o `.iaw/` já faz

O `ia_workflow` já cobre boa parte do que `AGENTS.md` resolve, só que
espalhado em arquivos com objetivos mais específicos:

| Necessidade que `AGENTS.md` cobre | Equivalente hoje no `iaw` |
|---|---|
| Regras de stack/arquitetura que a IA não pode violar | `.iaw/stack.md` |
| Contexto do projeto (o que é, como funciona) | `.iaw/contexto.md` |
| Comportamento especializado por tipo de tarefa | `.iaw/skills/<nome>/SKILL.md`, `.iaw/agents/<nome>/` |
| Caminhos que a IA nunca deve tocar | `sandbox.blocked_paths` (por *step* do workflow, não global) |
| Ponto único e previsível onde **qualquer** agente de IA (não só o `iaw`) olha primeiro | **Não existe** |

A lacuna real é a última linha: hoje, se alguém abrir o repo do SUAP com
Claude Code, Cursor, Codex CLI etc. **sem passar pelo `iaw`**, nenhuma dessas
ferramentas sabe que `.iaw/stack.md` existe — `AGENTS.md` é o padrão que
todas elas já procuram automaticamente.

**Recomendação: adotar os dois, sem duplicar conteúdo.** Um `AGENTS.md` curto
na raiz do projeto (não do `ia_workflow` em si, dos projetos que o `iaw`
gerencia, como o SUAP) que:

1. Diz o básico universal (comandos de build/test, convenções que fogem do
   padrão da linguagem);
2. Tem uma linha apontando para `.iaw/stack.md`/`.iaw/contexto.md` como fonte
   detalhada de regras de arquitetura — em vez de copiar o conteúdo.

Isso faz qualquer agente de IA (com ou sem `iaw`) achar o contexto certo, sem
manter duas fontes de verdade divergindo com o tempo.

---

## 6. Comparação com o `ia_workflow` hoje

Boa notícia: o `iaw` **já nasceu como uma implementação própria de SDD** — o
próprio `docs/WORKFLOWS.md` rotula o workflow `nova_feature` como
"Nova funcionalidade (Spec-Driven)". A tabela abaixo mapeia etapa a etapa:

| Etapa SDD | Equivalente no `iaw` hoje | Gap |
|---|---|---|
| Constitution (princípios) | `.iaw/stack.md` + `.iaw/contexto.md` | Cobre "regras técnicas", mas não princípios de processo (ex.: "sempre teste antes de implementar" hoje é uma convenção da skill `backend_tdd`, não uma regra declarada e reforçada por gate) |
| Specify | Etapa `ask_clarifying_questions` do workflow + a Issue do GitLab baixada por `iaw start-task` | A Issue vira `1_requisitos_validados.md`, mas não tem uma estrutura fixa (user stories + critérios de aceite) — depende de como a Issue foi escrita |
| Clarify | Mesma etapa `ask_clarifying_questions`, com `require_human_approval` | Já existe como conceito (gate), falta o padrão de marcar ambiguidade explicitamente (`[NEEDS CLARIFICATION]`) em vez de só perguntar |
| Plan | Etapa `generate_artifact` (planejamento de arquitetura) | Existe, mas o artefato é transitório (limpo no fim da task) — decisões relevantes não sobrevivem além da feature |
| RFC / ADR | **Não existe** | Ver recomendação abaixo |
| Tasks | Implícito nas etapas do workflow YAML (`depends_on`) | O workflow já É uma lista de tasks ordenada — não falta muito, falta só granularidade menor quando a feature é grande |
| Implement | `execute_ai_coding` (com `skill:`/`subagent:`) | Já implementado, com TDD via skill |
| Testes de contrato antes de integração | Parcial — `run_browser_harness` faz prova visual, mas não é "contract-first" | Gap pequeno, específico de integrações entre serviços |
| AGENTS.md | **Não existe** | Ver seção 5 |

### Recomendação priorizada (o que adotar primeiro)

1. **`docs/adr/` centralizado** (mais barato de adotar, maior retorno): um
   arquivo por decisão de arquitetura que precise ser lembrada depois.
   Template de 4 seções (Contexto / Decisão / Consequências / Alternativas
   consideradas) já basta. Não exige mudar nada no `iaw` — é só uma
   convenção de pasta + talvez uma skill `write-adr` para a IA preencher o
   template.
2. **`AGENTS.md` na raiz dos projetos gerenciados pelo `iaw`** apontando para
   `.iaw/stack.md`/`.iaw/contexto.md` — baixo esforço, destrava qualquer
   outro agente de IA que não passe pelo `iaw`.
3. **Persistir (não limpar) o artefato de plano quando ele vira uma decisão
   relevante**: hoje `publish.cleanup_workspace()` apaga `.iaw_workspace/`
   no fim da task. Vale um passo manual/opt-in de "promover" o plano gerado
   para um ADR antes da limpeza, em vez de criar um sistema de spec
   persistente por feature do zero (que seria redundante com o que o GitLab
   Issue + MR já registram).
4. **Marcador explícito de ambiguidade** na etapa `ask_clarifying_questions`
   (ex.: a IA usar `[PRECISA_CLARIFICAR: ...]` no artefato) — muda só o
   prompt da ação, não a arquitetura do runner.

O que **não** vale a pena adotar agora: recriar a estrutura `specs/<NNN>/`
do Spec Kit inteira (spec.md + plan.md + data-model.md + contracts/ +
research.md + quickstart.md + tasks.md) — é feita pra times maiores e
múltiplas features simultâneas competindo por contexto; para o uso atual
(um dev, tarefas vinculadas 1:1 a Issues do GitLab), o par
`.iaw_workspace/` (efêmero, por task) + `docs/adr/` (permanente, por
decisão) cobre o mesmo problema com bem menos artefato pra manter.

---

## Fontes

- [GitHub Blog — Spec-driven development with AI](https://github.blog/ai-and-ml/generative-ai/spec-driven-development-with-ai-get-started-with-a-new-open-source-toolkit/)
- [github/spec-kit (repo)](https://github.com/github/spec-kit) e [spec-driven.md](https://github.com/github/spec-kit/blob/main/spec-driven.md)
- [Spec Kit — documentação oficial](https://github.github.com/spec-kit/)
- [Kiro — Specs (docs oficiais)](https://kiro.dev/docs/specs/)
- [Kiro — Kiro and the future of AI spec-driven software development](https://kiro.dev/blog/kiro-and-the-future-of-software-development/)
- [Architectural Decision Records — adr.github.io](https://adr.github.io/)
- [Rust RFC Book — 0002-rfc-process](https://rust-lang.github.io/rfcs/0002-rfc-process.html)
- [rust-lang/rfcs (repo)](https://github.com/rust-lang/rfcs)
- [AGENTS.md — site oficial](https://agents.md/)
- [agentsmd/agents.md (repo)](https://github.com/agentsmd/agents.md)

## Ver também

- [docs/WORKFLOWS.md](WORKFLOWS.md) — formato dos workflows YAML do `iaw` hoje.
- [docs/GUIA_DESENVOLVEDOR.md](GUIA_DESENVOLVEDOR.md) — uso completo do `iaw`.
- [docs/PLANO.md](PLANO.md) — decisões e arquitetura originais do projeto.
