# Interface Gráfica (`iaw gui`)

Aplicativo local (janela nativa ou navegador) que expõe o mesmo backend do
`iaw` por trás de uma interface visual, dividida em três áreas: **Workflow
Dev**, **Ferramentas** (gerenciador de tasks + Microsoft Teams) e
**Configurações**, além de uma aba de **Ajuda** com busca na documentação.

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
2. **Motor de IA** — engine padrão (`pi-coding`, `antigravity`, `aider`) e,
   opcionalmente, o modelo usado para gerar o resumo de gravações.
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
3. Ao terminar, clique **Finalizar** (ou **Parar Gravação**): informe um
   resumo manual ou deixe em branco para a IA gerar um a partir dos
   screenshots/janelas. Isso fecha a Task/Issue no GitLab.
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

### 3.6 Ajuda

Lista e busca em todos os documentos de `docs/` (inclusive este) direto na
interface, sem sair do app.

## 4. Solução de problemas

| Sintoma | Causa provável | Solução |
|---------|----------------|---------|
| `dependências da GUI não instaladas` | `fastapi`/`uvicorn` ausentes | `pip install -e '.[gui]'` |
| Janela nativa não abre, cai pro navegador | `pywebview` sem backend GTK/Qt disponível (comum em WSL) | comportamento esperado; use `--browser` para pular a tentativa |
| `gio: ... Operation not supported` no WSL, navegador não abre sozinho | versões antigas do `iaw` chamavam `webbrowser.open` direto, que não funciona no WSL | já corrigido — o `iaw gui` atual detecta WSL e abre via `wslview`/PowerShell; se mesmo assim falhar, abra a URL mostrada no terminal manualmente |
| Task Manager ou Teams não carregam | GitLab/Teams não configurados | preencha em Configurações |
| Login do Teams nunca confirma | código expirado (padrão ~15 min) ou permissões do App Registration incompletas | clique **Entrar** de novo; confira `Calendars.ReadWrite`/`OnlineMeetings.ReadWrite`/`User.Read` no Azure AD |
| Finalizar task/evidência trava ou dá erro | GitLab fora do ar, IA sem resposta, etc. | **Cancelar (descartar)** no card da gravação (ou `iaw cancel-recording`) — descarta screenshots, não mexe no GitLab |

## Ver também

- [Guia do Desenvolvedor](GUIA_DESENVOLVEDOR.md) — uso completo do `iaw` por linha de comando.
- [Gestão de Tarefas no GitLab](GESTAO_TAREFAS_GITLAB.md) — detalhes de `iaw create`/`iaw relatorio tasks`.
