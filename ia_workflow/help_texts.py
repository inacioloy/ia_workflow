"""Textos de ajuda detalhada para o comando `iaw help`."""

from __future__ import annotations

COMMAND_HELP: dict[str, dict] = {
    "setup": {
        "resumo": "Configura as credenciais globais da ferramenta (uma única vez).",
        "detalhe": (
            "Assistente interativo que pergunta token do GitLab, URL do GitLab, "
            "projeto padrão, motor de IA, seu nome e diretório dos relatórios. "
            "Grava tudo em ~/.config/ia_workflow/config.toml."
        ),
        "exemplos": ["iaw setup"],
    },
    "config": {
        "resumo": "Gerencia a configuração global (set/get/list).",
        "detalhe": (
            "Lê e grava chaves do ~/.config/ia_workflow/config.toml. "
            "O token do GitLab é sempre mascarado na exibição.\n"
            "Chaves: gitlab_url, gitlab_token, gitlab_project, default_engine, "
            "default_model, default_agent, dev_name, relatorio_path, "
            "auto_write_files, skill_repo, context_max_chars, "
            "context_max_file_chars, recording_shot_interval, recording_monitor, "
            "teams_client_id, teams_tenant_id, teams_timezone."
        ),
        "exemplos": [
            "iaw config set default_engine antigravity",
            "iaw config set default_model gemini-3.1-pro-high",
            "iaw config list",
        ],
    },
    "init": {
        "resumo": "Cria/reconfigura a pasta .iaw/ no projeto atual.",
        "detalhe": (
            "Assistente que pergunta a stack e onde ficam os testes, e gera a "
            "estrutura .iaw/ (stack.md, contexto.md, README.md, workflows "
            "nova_feature/bug_fix/refatoracao, skill padrão, templates e pastas). "
            "Se detectar o projeto SUAP, importa as skills/agentes existentes "
            "do legado (.agents/skills, .claude/agents, .opencode/agent) e, se "
            "faltar algum, cria os padrões (backend_tdd, sentry-fix, mr-format, "
            "generate-test, suap-frontend, e2e-tester). "
            "Por padrão não analisa o projeto: use `iaw init --analyze` (ou "
            "`iaw analyze`) para preencher stack.md/contexto.md com a IA. "
            "Commita o .iaw/ para o time."
        ),
        "exemplos": ["iaw init", "iaw init --analyze", "iaw init && iaw analyze"],
    },
    "analyze": {
        "resumo": "Analisa o projeto e preenche .iaw/stack.md e .iaw/contexto.md.",
        "detalhe": (
            "Coleta um fingerprint do repositório (stack detectada, árvore de "
            "arquivos e arquivos-chave) e pede ao motor de IA que gere versões "
            "ricas de stack.md (guardrails técnicos) e contexto.md (domínio). "
            "Se a IA falhar, usa heurísticas simples para não deixar os arquivos "
            "vazios. Use --dry-run para pré-visualizar."
        ),
        "exemplos": ["iaw analyze", "iaw analyze --dry-run"],
    },
    "create": {
        "resumo": "Cria um work item (Task/Issue) no GitLab do projeto configurado.",
        "detalhe": (
            "Pergunta o título (ou use --title) e cadastra o work item no projeto "
            "GitLab (padrão: gitlab_project da config) com assignee = seu usuário. "
            "--task cria uma Task; com --demanda adiciona o label 'demandas' "
            "(task de demanda). --issue cria uma Issue com label 'bug' (erro). "
            "Todo work item recebe o label do mês atual (ex: SET/2026)."
        ),
        "exemplos": [
            "iaw create --task --title \"Corrigir N+1 nos diários\"",
            "iaw create --task --demanda --title \"Nova tela de relatórios\"",
            "iaw create --issue --title \"Erro 500 ao salvar boletim\"",
        ],
    },
    "add-evidence": {
        "resumo": "Inicia a gravação de evidências para anexar a uma Issue/Task já existente.",
        "detalhe": (
            "Valida que a Issue/Task informada existe e inicia a mesma gravação "
            "(janelas + screenshots) usada por `iaw create --recording`, mas sem "
            "criar nem alterar o item. Encerre com `iaw finish-evidence`."
        ),
        "exemplos": [
            "iaw add-evidence --issue 4512",
            "iaw add-evidence --issue 4512 --monitor 1 --shot-interval 15",
        ],
    },
    "finish-evidence": {
        "resumo": "Encerra a gravação de evidências e comenta na Issue/Task.",
        "detalhe": (
            "Encerra a gravação iniciada por `iaw add-evidence`, sugere um resumo "
            "a partir dos screenshots/janelas, pergunta quais anexar (até 5) e "
            "posta tudo como **comentário** na Issue/Task — sem fechar o item nem "
            "mudar título/labels."
        ),
        "exemplos": ["iaw finish-evidence"],
    },
    "teams": {
        "resumo": "Integração com Microsoft Teams (reuniões via Microsoft Graph).",
        "detalhe": (
            "login: autentica via device code (MSAL) e testa a conexão.\n"
            "meetings: lista as reuniões da agenda nos próximos N dias (--days).\n"
            "schedule: agenda uma reunião do Teams (--subject, --date, --time, "
            "--duration, --attendees, --message), notificando os participantes "
            "por e-mail.\n"
            "Requer um App Registration no Azure AD (client público, permissões "
            "Calendars.ReadWrite/OnlineMeetings.ReadWrite/User.Read) configurado "
            "em `iaw config set teams_client_id <app-id>`."
        ),
        "exemplos": [
            "iaw teams login",
            "iaw teams meetings --days 14",
            "iaw teams schedule --subject \"Alinhamento\" --date 2026-09-20 --time 14:00 --attendees fulano@empresa.com,ciclana@empresa.com",
        ],
    },
    "relatorio": {
        "resumo": "Gera relatórios a partir dos work items do GitLab.",
        "detalhe": (
            "Subcomando `tasks`: relatório mensal dos work items do usuário do token "
            "(autor ou assignee), dividido em três listas — task geral, erros (issues) "
            "e demandas. O item entra se tiver o label do mês (prioridade) ou se tiver "
            "sido fechado dentro do mês (data de fechamento); itens com mais de um "
            "label de mês aparecem em todos os meses correspondentes. Indica categoria, "
            "papel ('autor'/'resolvido por') e status. Com --incluir-abertos, inclui "
            "itens abertos com o label do mês ao final (status 'execução')."
        ),
        "exemplos": [
            "iaw relatorio tasks SET/2026",
            "iaw relatorio tasks SET/2026 --incluir-abertos",
            "iaw relatorio tasks --project-id cosinf/suap",
        ],
    },
    "start-task": {
        "resumo": "Inicia uma tarefa a partir de uma Issue do GitLab (Task-First).",
        "detalhe": (
            "Baixa a Issue, cruza com o .iaw/stack.md e gera o artefato "
            ".iaw_workspace/1_requisitos_validados.md + contexto.json. "
            "Use --project-id se o projeto padrão não estiver configurado."
        ),
        "exemplos": [
            "iaw start-task 4512",
            "iaw start-task 4512 --project-id cosinf/suap",
        ],
    },
    "run": {
        "resumo": "Orquestra a IA pelo workflow YAML (.iaw/workflows).",
        "detalhe": (
            "Executa as etapas do workflow na ordem (depends_on), chamando o "
            "motor de IA, rodando comandos de terminal e parando nos gates de "
            "aprovação humana. Registra a execução em `iaw status`.\n"
            "Use --issue-id (ou --task) para indicar a tarefa alvo; senão o id "
            "é inferido da branch ou do workspace. --notify avisa ao terminar. "
            "--log mostra o log de execução da IA (prompt, contexto e saída). "
            "--create-mr abre um Merge Request ao final (por padrão, não cria MR: "
            "apenas gera o resumo e registra a atividade no relatório).\n"
            "Cada step pode ter `skill:` (Agente Principal) ou `subagent:`/`agent:` "
            "(Especialista isolado), além de `description:` para o monitoramento. "
            "`allow_no_change: true` permite à IA pular a etapa quando nada "
            "precisar ser feito."
        ),
        "exemplos": [
            "iaw run --workflow bug_fix --issue-id 4512",
            "iaw run --task 4512 --workflow nova_feature --notify --log",
            "iaw run --workflow bug_fix --issue-id 4512 --create-mr",
        ],
    },
    "finish-task": {
        "resumo": "Encerra a tarefa: resumo + relatório (+ MR com --create-mr).",
        "detalhe": (
            "Gera o git diff, pede resumo executivo à IA e registra a atividade "
            "no relatório mensal. Por padrão **não** abre Merge Request; use "
            "--create-mr para abrir. Limpa o .iaw_workspace/ ao final.\n"
            "Se houver uma gravação ativa de `iaw create --recording`, encerra "
            "essa gravação em vez do fluxo normal. Para gravações de "
            "`iaw add-evidence`, use `iaw finish-evidence`."
        ),
        "exemplos": [
            "iaw finish-task",
            "iaw finish-task --create-mr",
            "iaw finish-task --summary \"Correção de N+1 nos diários\"",
        ],
    },
    "cancel-recording": {
        "resumo": "Cancela a gravação ativa sem enviar nada ao GitLab (descarta screenshots).",
        "detalhe": (
            "Use quando `iaw finish-task`/`iaw finish-evidence` travar ou der erro "
            "(GitLab fora do ar, motor de IA sem resposta, etc.) e você só quiser "
            "destravar: para o processo de captura e apaga a sessão/screenshots "
            "locais. A task/issue no GitLab não é alterada. Pede confirmação, a "
            "menos que use --yes."
        ),
        "exemplos": ["iaw cancel-recording", "iaw cancel-recording --yes"],
    },
    "status": {
        "resumo": "Mostra o andamento das execuções.",
        "detalhe": (
            "Lista o histórico de execuções do `iaw run` (running/success/failed) "
            "com workflow e issue."
        ),
        "exemplos": ["iaw status"],
    },
    "skill": {
        "resumo": "Gerencia as skills do projeto (.iaw/skills/).",
        "detalhe": (
            "list: lista as skills instaladas (mostra habilitada/desabilitada e score dos evals).\n"
            "create: cria uma nova skill em branco para editar.\n"
            "add: instala uma skill de uma fonte central (caminho local ou URL Git).\n"
            "update \\[nome]: atualiza uma skill (ou todas) a partir da fonte — com trava de "
            "qualidade: se a skill tiver golden dataset (.iaw/evals/<nome>/), só aplica a "
            "atualização se o score do eval da nova versão for >= ao baseline atual; senão "
            "fica bloqueada e a versão local é mantida.\n"
            "enable/disable <nome>: habilita/desabilita uma skill — desabilitada, o runner "
            "ignora e usa a skill padrão em vez dela.\n"
            "history <nome>: mostra o histórico de atualizações (autor + score + se foi aplicada).\n"
            "Para mapear uma skill num workflow, use `skill: <nome>` no step. Também dá pra "
            "gerenciar tudo isso (toggle, atualizar, ver histórico) pela seção Skills da `iaw gui`."
        ),
        "exemplos": [
            "iaw skill list",
            "iaw skill create frontend-suap --description \"Design system do SUAP\"",
            "iaw skill add django-security --source https://github.com/sua-org/ia-skills.git",
            "iaw skill update",
            "iaw skill update django-security",
            "iaw skill disable django-security",
            "iaw skill history django-security",
        ],
    },
    "import-legacy": {
        "resumo": "Importa skills/agents/hooks do legado para .iaw/ (não apaga nada).",
        "detalhe": (
            "Copia .agents/, .claude/, .opencode/ e arquivos de contexto da raiz "
            "para a estrutura canônica .iaw/. Use --dry-run para pré-visualizar."
        ),
        "exemplos": [
            "iaw import-legacy --dry-run",
            "iaw import-legacy --source /caminho/do/projeto",
        ],
    },
    "eval": {
        "resumo": "Roda os evals (Golden Dataset + LLM-as-a-Judge) de skills.",
        "detalhe": (
            "Testa uma skill (ou 'all') contra os casos em .iaw/evals/ e compara "
            "o score com o baseline. Regressão retorna exit code 1. "
            "--update-baseline aceita o score atual; --no-block só reporta."
        ),
        "exemplos": [
            "iaw eval django_security",
            "iaw eval all",
            "iaw eval django_security --update-baseline",
        ],
    },
    "install-hooks": {
        "resumo": "Instala o hook de pre-commit que roda os evals das skills alteradas.",
        "detalhe": (
            "Grava .iaw/hooks/pre-commit-eval e instala em .git/hooks/pre-commit "
            "(sem sobrescrever um hook existente; --force para substituir)."
        ),
        "exemplos": ["iaw install-hooks", "iaw install-hooks --force"],
    },
    "version": {
        "resumo": "Exibe a versão da ferramenta.",
        "detalhe": "Mostra a versão instalada do ia_workflow.",
        "exemplos": ["iaw version"],
    },
    "gui": {
        "resumo": "Abre a interface gráfica local (janela nativa ou navegador).",
        "detalhe": (
            "Sobe o backend local (FastAPI) e abre a interface com Workflow Dev "
            "(criar/finalizar task e evidência), Ferramentas (gerenciador de tasks "
            "+ Microsoft Teams) e Configurações. Por padrão tenta abrir uma janela "
            "nativa (pywebview); se não estiver instalado/disponível, cai para o "
            "navegador padrão automaticamente. Requer `pip install -e '.\\[gui]'`.\n"
            "--browser força o navegador; --no-window só sobe o servidor (Ctrl+C "
            "para encerrar)."
        ),
        "exemplos": [
            "iaw gui",
            "iaw gui --browser",
            "iaw gui --port 9000 --no-window",
        ],
    },
}


def all_commands() -> list[str]:
    return list(COMMAND_HELP)
