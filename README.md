# ia_workflow

**CLI de orquestração de IA para desenvolvimento assistido.**

O `ia_workflow` (comando **`iaw`**) padroniza o uso de IA em equipe, independente
da ferramenta de cada desenvolvedor (Pi Coding, Aider, Claude, etc.), combinando
**Artifact-Driven Development** + **Graph Engineering** e integrando **GitLab** e o
**relatório mensal de atividades**.

## Por quê?

- ❌ Sem padrão: cada dev usa uma IA diferente, com prompts ad-hoc.
- ❌ Alucinação arquitetural: a IA sugere padrões/bibliotecas que violam o projeto.
- ❌ Burocracia manual: atrelar código a Issues/MRs e relatórios na mão.

- ✅ **Context as Code**: as regras vivem em `.iaw/`, versionadas no projeto.
- ✅ **Artifact-Driven**: a IA valida artefatos antes de gerar código.
- ✅ **Graph Engineering**: workflows YAML orquestram as etapas com gates.
- ✅ **Task-First**: tudo começa em uma Issue do GitLab e termina no relatório.

## Instalação

```bash
git clone git@github.com:inacioloy/ia_workflow.git
cd ia_workflow
python3 -m venv .venv && source .venv/bin/activate
pip install -e .              # básico
pip install -e '.[browser]'   # + Playwright (prova visual)
pip install -e '.[gui]'       # + interface gráfica local (iaw gui)
```

## Uso rápido

```bash
iaw setup                      # configura token GitLab, engine, nome, caminho do relatório
iaw init                       # cria a pasta .iaw/ no projeto atual

iaw start-task 4512            # baixa a Issue do GitLab e gera o artefato

iaw create --task --title "Corrigir N+1 nos diários"      # task geral
iaw create --task --demanda --title "Nova tela de relatórios"  # demanda
iaw create --issue --title "Erro 500 ao salvar boletim"   # erro (bug)
iaw create --task --title "Enviar RIT" --recording  # grava janelas + screenshots
iaw relatorio tasks SET/2026   # tasks/issues fechadas do mês (com categoria)
iaw relatorio tasks SET/2026 --pgd  # texto puro p/ colar em text area (título - link)

iaw run --workflow bug_fix --issue-id 4512   # orquestra a IA (indicando a tarefa)
iaw run --workflow bug_fix --issue-id 4512 --log   # idem, com log de execução da IA
iaw run --workflow bug_fix --issue-id 4512 --create-mr   # idem, abrindo MR ao final
iaw finish-task                # resumo + relatório (+ MR com --create-mr)

iaw gui                        # interface gráfica local (janela nativa ou navegador)
```

## Motores de IA suportados

| Motor | Como funciona | Configurar |
|-------|---------------|-----------|
| **Pi Coding** | RPC/JSONL (`pi --mode rpc`) | `iaw config set default_engine pi-coding` |
| **Aider** | subprocess (`aider --message`) | `iaw config set default_engine aider` |
| **Antigravity** | CLI oficial `agy --print` (OAuth, **sem API key**) | `iaw config set default_engine antigravity` |
| **Claude Code** | CLI oficial `claude --print` (login já feito na máquina, **sem API key**) | `iaw config set default_engine claude` |

Para Antigravity, escolha o modelo com `iaw config set default_model <id>`
(ex.: `gemini-3.1-pro-high`). Veja os modelos com `agy models`.

Para Claude Code, o modelo é opcional (`iaw config set default_model sonnet`
— aceita alias como `sonnet`, `opus`, `fable` ou o nome completo do modelo).

**Janela de contexto** (funciona com qualquer motor):

```bash
iaw config set context_max_chars 80000        # limite total anexado ao prompt
iaw config set context_max_file_chars 20000   # limite por arquivo
```

Arquivos acima do limite são truncados/omitidos com aviso no prompt — evita
estourar a janela do modelo quando o `.iaw/` e os artefatos crescem.

**Gravação de atividades** (`iaw create --recording`):

```bash
iaw config set recording_shot_interval 30     # segundos entre screenshots (padrão 30)
iaw config set recording_summary_model gemini-3.8-flash-high  # modelo rápido p/ resumo por visão
iaw config set recording_monitor 0             # 0 = todos os monitores (padrão); 1 = primário; 2 = segundo
```

Os screenshots ficam em `~/.config/ia_workflow/recording/` e são apagados no
`iaw finish-task`.

## Conceitos-chave

| Conceito | O que é |
|----------|---------|
| **Context as Code** | Regras do projeto em `.iaw/` (stack.md, contexto.md) |
| **Artifact-Driven** | Artefatos validados antes do código (requisitos → spec → código) |
| **Graph Engineering** | Workflows YAML com `depends_on` e gates de aprovação |
| **Skills / Agents** | Pacotes reutilizáveis em `.iaw/skills/` e `.iaw/agents/` |
| **Skill padrão** | `.iaw/skills/default/` é criada no `init` e usada quando uma skill não existe |
| **Especialista por etapa** | Cada step delega com `skill:` (Agente Principal) ou `subagent:` (Especialista) |
| **Etapa opcional** | `allow_no_change: true` deixa a IA pular a etapa quando não há trabalho |
| **Task-First** | Fluxo ancorado em Issues do GitLab |
| **Evals / LLMOps** | Golden Dataset + LLM-as-a-Judge contra regressão |

### Especialistas por etapa (`skill:` / `subagent:`)

```yaml
# .iaw/workflows/bug_fix.yaml
steps:
  - id: 1_analisar_erro
    action: generate_artifact
    skill: sentry-fix           # Agente Principal (.iaw/skills/sentry-fix/SKILL.md)

  - id: 2_corrigir_frontend
    action: execute_ai_coding
    subagent: suap-frontend     # Especialista isolado (.iaw/agents/suap-frontend/)
    allow_no_change: true       # pula se não houver ajuste de frontend
```

## Comandos

| Comando | Descrição |
|---------|-----------|
| `iaw setup` | Configura credenciais globais |
| `iaw config set/get/list` | Gerencia a config global |
| `iaw init [--analyze]` | Cria/reconfigura `.iaw/` (com `--analyze`, preenche stack/contexto via IA) |
| `iaw analyze [--dry-run]` | Analisa o projeto e preenche stack.md/contexto.md (IA) |
| `iaw start-task <id>` | Baixa Issue do GitLab e gera artefato inicial |
| `iaw create [--task\|--issue] [--demanda] [--title <t>] [--recording]` | Cria Task/Issue no GitLab (assignee = você, label do mês; `--recording` grava janelas + screenshots) |
| `iaw relatorio tasks <label>` | Lista tasks/issues fechadas do mês (task geral/demanda/erro) |
| `iaw run [--workflow <n>] [--issue-id <id>] [--log] [--create-mr]` | Orquestra o workflow (tarefa, log e/ou abrindo MR ao final) |
| `iaw finish-task` | Atualiza o relatório (com `--create-mr`, abre o MR); encerra a gravação de `iaw create --recording` (resumo por visão via Gemini/agy) |
| `iaw cancel-recording [--yes]` | Cancela a gravação ativa sem enviar nada ao GitLab (descarta screenshots) — use se o finish travar/der erro |
| `iaw status` | Acompanha execuções |
| `iaw skill list/create/add/update/enable/disable/history` | Gerencia skills (criar, instalar, atualizar com trava de qualidade via evals, habilitar/desabilitar, ver histórico de versões) |
| `iaw import-legacy [--dry-run]` | Centraliza skills/agents do legado em `.iaw/` |
| `iaw eval <skill\|all>` | Evals de qualidade (Golden Dataset) |
| `iaw install-hooks` | Hook pre-commit que bloqueia regressão |
| `iaw gui [--browser\|--no-window] [--port <p>]` | Abre a interface gráfica local (janela nativa ou navegador) |
| `iaw version` | Exibe a versão |

## Documentação

| Documento | Conteúdo |
|-----------|----------|
| [Interface Gráfica](docs/GUI.md) | ⭐ `iaw gui` — passo a passo de uso (Workflow Dev, Task Manager, Relatórios, Skills, Teams, Configurações) |
| [Entendendo Workflows](docs/WORKFLOWS.md) | ⭐ Formato do YAML, ações, `skill:`/`subagent:`, gates e funcionamento |
| [Guia do Desenvolvedor](docs/GUIA_DESENVOLVEDOR.md) | ⭐ Uso completo: conceitos, config, workflows, relatório, monitoramento |
| [Gestão de Tarefas no GitLab](docs/GESTAO_TAREFAS_GITLAB.md) | ⭐ Como usar `iaw create` e `iaw relatorio tasks` (Tasks/Issues e labels) |
| [Exemplos de Fluxos Dev](docs/exemplos_fluxos_dev.md) | Passo a passo no SUAP (bug e nova funcionalidade) + como chamar o `iaw` |
| [Spec-Driven Development](docs/SPEC_DRIVEN_DEVELOPMENT.md) | Pesquisa: fluxo/artefatos de SDD, RFCs por projeto vs. feature, AGENTS.md, e como isso se compara ao `iaw` hoje |
| [Plano de Implementação](docs/PLANO.md) | Fases, decisões e arquitetura |
| [Migração do SUAP](docs/MIGRACAO_SUAP.md) | Análise das pastas legadas → `.iaw/` |
| [Evals](docs/EVALS.md) | Como testar skills/agents (Golden Dataset) |

## Estrutura

```
ia_workflow/                 # repositório da ferramenta
├── pyproject.toml
├── ia_workflow/             # pacote Python
│   ├── cli.py               # comandos (Typer)
│   ├── runner.py            # orquestrador de workflows
│   ├── workflow_parser.py   # parser YAML (grafos)
│   ├── evals.py             # Golden Dataset + LLM-as-a-Judge
│   ├── skills.py            # gerenciador de skills
│   ├── gitlab_client.py     # integração GitLab
│   ├── work_items.py        # create/relatorio de Tasks e Issues (labels do mês)
│   ├── recorder.py          # gravação de janelas + screenshots (iaw create --recording)
│   ├── publish.py           # finish-task (resumo + relatório; MR opcional)
│   ├── reports.py           # relatório mensal
│   ├── teams_client.py      # integração Microsoft Teams (Microsoft Graph)
│   ├── api.py               # backend FastAPI da interface gráfica (iaw gui)
│   ├── gui/                 # frontend estático da interface gráfica (HTML/CSS/JS)
│   └── engines/             # Pi Coding (RPC), Aider e Antigravity (subprocess/CLI)
└── docs/                    # documentação

<projeto>/.iaw/              # Context as Code (versionado no projeto)
├── stack.md / contexto.md
├── workflows/  skills/  agents/  templates/  hooks/  evals/
```

## Licença

MIT — veja [LICENSE](LICENSE).
