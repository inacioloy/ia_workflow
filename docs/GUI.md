# Interface Gráfica (`iaw gui`)

Aplicativo local (janela nativa ou navegador) que expõe o mesmo backend do
`iaw` por trás de uma interface visual, dividida em seções: **Workflow Dev**,
**Ferramentas** (gerenciador de tasks + Microsoft Teams), **Relatórios**,
**Skills** e **Configurações**, além de uma aba de **Ajuda** com busca na
documentação.

Não é um produto separado: `iaw gui` sobe um servidor FastAPI em
`127.0.0.1` e abre uma janela apontando para ele. Fechar a janela (ou
`Ctrl+C` no terminal) encerra o servidor.

## 1. Instalação

A GUI é uma dependência opcional (não pesa na instalação básica do `iaw`):

```bash
cd ia_workflow
source .venv/bin/activate
pip install -e '.[gui]'
```

Isso instala `fastapi`, `uvicorn`, `pywebview` (janela nativa) e `msal` +
`requests` (necessários para a aba do Microsoft Teams).

> **pywebview no Linux/WSL**: a janela nativa depende de um backend GTK ou
> Qt instalado no sistema. Se não houver um disponível (comum em WSL sem
> WSLg), o `iaw gui` detecta isso automaticamente e cai para o navegador —
> não é necessário fazer nada, é só o comportamento esperado. No WSL, abrir
> o navegador também é tratado à parte: em vez do `gio`/`xdg-open` do Linux
> (que não sabe repassar a URL pro Windows), o `iaw` tenta `wslview` (se o
> pacote `wslu` estiver instalado) e, na falta dele, abre direto no
> navegador padrão do Windows via PowerShell/`cmd.exe`.

## 2. Abrir a interface

```bash
iaw gui                    # tenta janela nativa; se não der, abre no navegador
iaw gui --browser          # força abrir no navegador padrão
iaw gui --port 9000        # muda a porta local (padrão: 8420)
iaw gui --no-window        # só sobe o servidor (Ctrl+C para encerrar); útil p/ acessar de outro dispositivo na rede
```

O terminal mostra a URL (`http://127.0.0.1:<porta>`) assim que o servidor
está pronto.

## 3. Passo a passo de uso

### 3.1 Primeira configuração

Na aba **Configurações**, preencha (uma vez):

1. **GitLab** — URL, Personal Access Token e o projeto padrão (`grupo/projeto`).
2. **Motor de IA** — engine padrão (`pi-coding`, `antigravity`, `aider`,
   `claude`) e, opcionalmente, o modelo usado para gerar o resumo de
   gravações. O motor `claude` usa o CLI `claude` (Claude Code) já
   autenticado na máquina — não precisa de API key separada.
3. **Gravação** — intervalo entre screenshots e qual monitor capturar.
4. **Desenvolvedor** — seu nome e o caminho onde o relatório mensal é salvo.
5. **Microsoft Teams** *(opcional)* — Client ID/Tenant ID de um App
   Registration no Azure AD, se for usar a integração de reuniões.

Cada bloco tem seu próprio botão "Salvar" — não precisa preencher tudo de
uma vez. O token do GitLab nunca é reexibido depois de salvo (o campo só
mostra "já configurado"); deixe em branco para manter o valor atual.

### 3.2 Criar e finalizar uma Task/Issue (Workflow Dev)

1. Aba **Workflow Dev** → **Nova Task** → preencha título, tipo (Task/Issue),
   se é demanda, e se quer gravar a tela (screenshots + janelas ativas
   durante o trabalho).
2. Trabalhe normalmente. Enquanto a gravação está ativa, um card mostra o
   cronômetro e os últimos screenshots capturados.
3. Ao terminar, clique **Finalizar** (ou **Parar Gravação**). Duas formas de
   preencher título/resumo:
   - Deixe os dois campos em branco e clique **Finalizar** — a IA gera os
     dois a partir dos screenshots/janelas automaticamente (pode levar até
     ~1 min; o botão mostra "Finalizando (gerando resumo por IA)...").
   - Ou clique **🤖 Sugerir com IA** para ver a sugestão antes, revisar/editar
     e só depois finalizar.
   Isso fecha a Task/Issue no GitLab — o toast de sucesso traz um link
   **Abrir no GitLab ↗** direto para o item.
4. Se o finalizar travar ou der erro (ex.: GitLab fora do ar, motor de IA sem
   resposta), clique **Cancelar (descartar)** no card da gravação — encerra o
   processo e apaga os screenshots locais sem enviar nada ao GitLab. Pela
   linha de comando: `iaw cancel-recording`.

> Os screenshots da sessão são apagados automaticamente depois do finish
> (a menos que você os tenha anexado à issue, opção marcada por padrão).

### 3.3 Adicionar evidências a uma Task/Issue já existente

1. Aba **Workflow Dev** → **Nova Evidência**, ou aba **Ferramentas** → botão
   **▶ Evidência** na linha da task desejada no gerenciador.
2. Informe o número (`#id`) da issue/task (e o projeto, se for diferente do
   padrão configurado) → **Iniciar Gravação**.
3. Ao terminar, **Finalizar Evidência**: posta um comentário na issue com o
   resumo e os screenshots, sem alterar título/status do item.

### 3.4 Gerenciador de Tasks (Ferramentas)

Lista as tasks/issues do mês (filtráveis por mês e por status
aberta/fechada/todas). Clicar numa linha abre a issue no GitLab; o botão
**▶ Evidência** inicia uma gravação de evidências para aquele item.

### 3.5 Microsoft Teams (Ferramentas)

Requer o Client ID configurado (ver 3.1). Ao abrir a aba:

1. Se ainda não autenticado, clique **Entrar** — aparece um código e um link
   (`microsoft.com/devicelogin`). Abra o link em qualquer dispositivo,
   informe o código e confirme o login da sua conta Microsoft.
2. A tela faz polling automático e, assim que o login é confirmado, mostra
   as próximas reuniões da sua agenda.
3. **Nova Reunião** agenda um evento com link do Teams e notifica os
   participantes informados (e-mails separados por vírgula).

### 3.6 Relatórios

Gera o mesmo relatório mensal do `iaw relatorio tasks`, sem terminal:

1. Aba **Relatórios** → informe o mês (`SET/2026`, opcional — padrão é o mês
   atual), o projeto (opcional) e se quer incluir itens abertos em execução.
2. **Gerar Relatório** mostra os itens agrupados por categoria (✅ task
   geral, 🐞 erros, 📦 demandas, 🔄 em execução), com total e clique para
   abrir cada item no GitLab.
3. **Copiar formato PGD** copia o texto puro (`título - link` por seção) para
   colar direto numa text area — o mesmo formato do `iaw relatorio tasks --pgd`.

### 3.7 Skills

Aba **Skills** — cada skill instalada em `.iaw/skills/` do projeto atual
aparece como um card com:

- **Toggle habilitar/desabilitar**: uma skill desabilitada deixa de ser usada
  pelos workflows (o runner cai na skill `default`) sem precisar desinstalar —
  útil pra testar uma skill nova com calma ou desativar uma problemática.
- **Score** (badge): resultado do último eval (`.iaw/evals/<nome>/`), se a
  skill tiver golden dataset definido.
- **Atualizar**: busca a versão mais recente na fonte central
  (`skill_repo`, configurável em Configurações → Motor de IA) e só aplica se
  o score do eval da nova versão for **maior ou igual** ao baseline atual —
  senão a atualização fica bloqueada e a versão local é mantida. Pode demorar
  (roda o motor de IA); o botão fica desabilitado com "Atualizando..." enquanto isso.
- **Histórico**: mostra cada atualização tentada — data, autor (do `git log`
  da fonte), score e se foi aplicada ou bloqueada.

Equivalente por linha de comando: `iaw skill list/enable/disable/update/history`
— ver [Guia do Desenvolvedor § 5](GUIA_DESENVOLVEDOR.md#5-skills).

### 3.8 Ajuda

Lista e busca em todos os documentos de `docs/` (inclusive este) direto na
interface, sem sair do app. Cada documento tem uma ou mais categorias
(**⚙️ Configuração**, **🛠️ Ferramentas**, **📘 Conceitos**) — use os filtros
acima da lista para achar rápido o artigo certo (ex.: "como configuro X" vs.
"como uso a ferramenta Y").

## 4. Solução de problemas

| Sintoma | Causa provável | Solução |
|---------|----------------|---------|
| `dependências da GUI não instaladas` | `fastapi`/`uvicorn` ausentes | `pip install -e '.[gui]'` |
| Janela nativa não abre, cai pro navegador | `pywebview` sem backend GTK/Qt disponível (comum em WSL) | comportamento esperado; use `--browser` para pular a tentativa |
| `gio: ... Operation not supported` no WSL, navegador não abre sozinho | versões antigas do `iaw` chamavam `webbrowser.open` direto, que não funciona no WSL | já corrigido — o `iaw gui` atual detecta WSL e abre via `wslview`/PowerShell; se mesmo assim falhar, abra a URL mostrada no terminal manualmente |
| Task Manager ou Teams não carregam | GitLab/Teams não configurados | preencha em Configurações |
| Login do Teams nunca confirma | código expirado (padrão ~15 min) ou permissões do App Registration incompletas | clique **Entrar** de novo; confira `Calendars.ReadWrite`/`OnlineMeetings.ReadWrite`/`User.Read` no Azure AD |
| Finalizar task/evidência trava ou dá erro | GitLab fora do ar, IA sem resposta, etc. | **Cancelar (descartar)** no card da gravação (ou `iaw cancel-recording`) — descarta screenshots, não mexe no GitLab |
| Aba Skills sempre vazia | `.iaw/` é por projeto — o `iaw gui` só enxerga as skills do diretório de onde foi iniciado | rode `iaw gui` de dentro do projeto (com `.iaw/skills/`), não da pasta do `ia_workflow` |
| Atualização de skill bloqueada | o score do eval da nova versão ficou menor que o baseline atual (regressão de qualidade) | esperado — veja o motivo no toast/histórico; a skill antiga (que já passava) foi mantida de propósito |

## Ver também

- [Guia do Desenvolvedor](GUIA_DESENVOLVEDOR.md) — uso completo do `iaw` por linha de comando.
- [Gestão de Tarefas no GitLab](GESTAO_TAREFAS_GITLAB.md) — detalhes de `iaw create`/`iaw relatorio tasks`.
