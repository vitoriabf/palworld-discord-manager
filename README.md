# Palworld Discord Manager

> 🎮 **É jogador?** Veja o [manual de uso no Discord](COMO-USAR.md).

Bot do Discord que liga, desliga, reinicia e monitora um servidor dedicado de Palworld hospedado em uma empresa de game hosting (Pterodactyl e compatíveis) ou em um VPS próprio (SSH + systemd). Desliga o servidor automaticamente quando fica vazio, com salvamento do mundo e proteções contra desligamento acidental.

## Arquitetura

```
Discord ──► Bot (este projeto, hospedado FORA do servidor de jogo)
                │
                ├──► API da hospedagem (Pterodactyl) ou SSH ──► liga/desliga o servidor
                │
                └──► REST API do Palworld (via túnel/VPN) ──► jogadores, announce, save
```

O bot precisa rodar em um ambiente que permaneça ligado quando o Palworld estiver desligado: um VPS pequeno, Raspberry Pi, computador em casa ou serviço de hospedagem de aplicações. Nunca dentro do próprio servidor de jogo.

## Antes de começar: qual é o seu caso?

Este projeto suporta dois cenários. Descubra o seu:

O painel onde você gerencia o servidor de Palworld tem cara de Pterodactyl (console ao vivo, botões Start/Stop/Restart, aba "File Manager")? Então é o caso `HOSTING_PROVIDER=pterodactyl`. Se você aluga um VPS e instalou o Palworld você mesmo, o caso é `HOSTING_PROVIDER=ssh`.

Importante: **cPanel não gerencia servidores de jogo.** Se a sua empresa te deu acesso a um cPanel, ele é para outra coisa (site, e-mail) ou é a área de faturamento. Pergunte ao suporte qual painel controla o *servidor de jogo* — há uma mensagem pronta para isso no final deste README.

## Passo a passo de instalação

### 1. Criar o bot no Discord Developer Portal

1. Acesse https://discord.com/developers/applications e clique em **New Application**.
2. Dê um nome (ex.: "Palworld Manager") e crie.
3. No menu lateral, vá em **Bot** → **Reset Token** → copie o token (é o `DISCORD_TOKEN`). Ele só aparece uma vez; guarde com segurança.
4. Ainda em Bot, desative "Public Bot" se quiser que só você possa adicioná-lo.

### 2. Adicionar o bot ao seu servidor

1. No menu lateral, vá em **OAuth2 → URL Generator**.
2. Marque os escopos `bot` e `applications.commands`.
3. Em permissões do bot, marque **Send Messages** e **Read Message History**.
4. Copie a URL gerada, abra no navegador e escolha seu servidor.

### 3. Copiar os IDs do Discord

1. No Discord, vá em Configurações → Avançado → ative **Modo Desenvolvedor**.
2. Clique com o botão direito no nome do servidor → **Copiar ID do servidor** (`DISCORD_GUILD_ID`).
3. Botão direito no canal onde os comandos serão usados → Copiar ID (`DISCORD_CHANNEL_ID`).
4. Crie um canal privado #palworld-logs e copie o ID (`DISCORD_LOG_CHANNEL_ID`).
5. Em Configurações do Servidor → Cargos, crie os cargos "Palworld" e "Palworld Admin"; botão direito em cada um → Copiar ID (`DISCORD_START_ROLE_ID` e `DISCORD_ADMIN_ROLE_ID`).

### 4. Obter as credenciais da hospedagem (caso Pterodactyl)

1. Faça login no painel do jogo (não no site de faturamento).
2. Clique no seu avatar → **Account** → **API Credentials**.
3. Crie uma chave (ela começa com `ptlc_`) → é o `HOSTING_API_TOKEN`.
4. Abra a página do seu servidor; a URL será algo como `https://painel.suahost.com/server/1a2b3c4d`. O trecho `1a2b3c4d` é o `HOSTING_SERVER_ID`.
5. A parte `https://painel.suahost.com` é o `HOSTING_API_URL`.

### 4b. Preparar o VPS (caso SSH)

1. Crie um serviço systemd para o Palworld (`/etc/systemd/system/palworld.service`).
2. Crie um usuário dedicado: `sudo adduser --disabled-password palbot`.
3. Gere uma chave para o bot: `ssh-keygen -t ed25519 -f id_ed25519 -N ""` e adicione a `.pub` em `/home/palbot/.ssh/authorized_keys`.
4. No `sudoers` (via `sudo visudo`), permita apenas os comandos exatos:
   ```
   palbot ALL=(root) NOPASSWD: /usr/bin/systemctl start palworld, /usr/bin/systemctl stop palworld, /usr/bin/systemctl restart palworld
   ```
5. Coloque a chave privada em `./data/id_ed25519` no host do bot e descomente o volume no `docker-compose.yml`.

### 5. Habilitar a REST API do Palworld (recomendado)

No arquivo `PalWorldSettings.ini` do servidor (a hospedagem geralmente expõe isso no painel):

```
AdminPassword="uma-senha-forte"
RESTAPIEnabled=True
RESTAPIPort=8212
```

**Não abra a porta 8212 para a internet.** Veja a seção "Protegendo a REST API" abaixo. Sem a REST API o bot ainda funciona, mas perde: lista de nomes de jogadores, avisos in-game e salvamento explícito antes de desligar (o desligamento gracioso do painel geralmente salva, mas com menos garantias).

### 6. Preencher o `.env`

```bash
cp .env.example .env
nano .env   # preencha cada campo seguindo os comentários
```

### 7. Executar localmente (para testar)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest          # todos os testes devem passar
python -m bot.main        # inicia o bot
```

### 8. Executar com Docker (produção)

```bash
docker compose up -d --build
docker compose logs -f    # acompanhe a inicialização
```

O container reinicia sozinho se cair (`restart: unless-stopped`) e tem healthcheck baseado em heartbeat: se o bot travar por mais de 2 minutos, o Docker o considera doente.

### 9. Testar o `/ligar`

1. No canal autorizado, digite `/ligar`. Se os comandos não aparecerem, aguarde 1 minuto (o Discord propaga comandos de guild rapidamente) ou reinicie o cliente do Discord.
2. Acompanhe o canal de logs: você verá "Inicialização solicitada", depois "servidor online".
3. Teste `/status` e `/jogadores`.
4. Teste uma negação: peça a alguém sem o cargo para usar `/desligar` — deve receber uma resposta efêmera de permissão negada.

### 10. Ajustar o desligamento automático

No `.env`:

```
EMPTY_SERVER_TIMEOUT_MINUTES=15    # tempo vazio antes de desligar
PLAYER_CHECK_INTERVAL_SECONDS=60   # frequência das consultas
REQUIRED_EMPTY_CHECKS=3            # consultas vazias consecutivas mínimas
```

Depois de editar: `docker compose up -d` (recria o container com o novo env).

### 11. Verificar logs

Três lugares, do mais amigável ao mais técnico: o canal #palworld-logs no Discord (eventos), `./logs/bot.log` (arquivo) e `docker compose logs` (stdout do container).

### 12. Atualizar o bot

```bash
git pull
docker compose up -d --build
```

O estado persiste em `./data/state.db`, então uma contagem de inatividade em andamento sobrevive à atualização.

### 13. Trocar de hospedagem

Graças à abstração `HostingProvider`, trocar de empresa se resume a: (a) se a nova também usa Pterodactyl, basta atualizar `HOSTING_API_URL`, `HOSTING_API_TOKEN` e `HOSTING_SERVER_ID`; (b) se usa outro sistema com API, crie uma classe nova em `hosting/` implementando os 5 métodos de `hosting/base.py` e registre-a em `hosting/factory.py`. Nada mais no projeto muda.

## Protegendo a REST API do Palworld

A REST API dá controle administrativo total. Nunca a exponha na porta pública. Opções em ordem de preferência:

1. **Rede privada da hospedagem** — se o bot e o servidor estão no mesmo provedor, use o IP interno.
2. **Tailscale** (mais fácil): instale no host do bot e no servidor de jogo; use o IP `100.x.y.z` no `PALWORLD_REST_API_URL`. Em game hosts sem acesso ao SO isso não é possível — aí a alternativa é o item 4.
3. **Túnel SSH**: `ssh -N -L 8212:localhost:8212 usuario@servidor` e aponte o bot para `http://localhost:8212`.
4. **Firewall com allowlist**: peça à hospedagem para liberar a porta 8212 apenas para o IP fixo do bot. Aceitável, mas inferior às opções acima.

## Procedimento de segurança

O `.env` nunca vai para o git (está no `.gitignore`). O bot roda como usuário não-root no container. Nenhum token, senha ou header de autenticação é logado — os módulos de rede recebem as credenciais no construtor e nunca as repassam a loggers. Steam IDs e IPs de jogadores nunca são exibidos no Discord (o modelo `PlayerInfo` nem armazena esses campos). Se um token vazar: revogue no Developer Portal (Discord) ou no painel (hospedagem) e gere outro; o bot detecta token inválido e encerra com mensagem clara.

## Procedimento de recuperação em caso de falha

Se o bot cair, o Docker o reinicia sozinho; ao voltar, ele lê `data/state.db` e retoma o estado (inclusive contagens de inatividade). Se a hospedagem ficar fora do ar, os comandos respondem com erro amigável e o monitor entra em modo fail-safe (nunca desliga sem confirmação). Se a consulta de jogadores ficar indisponível, o desligamento automático é suspenso e o evento é registrado — o servidor fica ligado por segurança. Se o servidor travar em `ERROR`, use `/status` para diagnosticar, resolva no painel e use `/ligar` novamente; o bot reconcilia seu estado com o real da hospedagem a cada comando. Em último caso, apague `data/state.db` com o bot parado — ele recomeça do zero sem perder nada do jogo (o estado do bot é só operacional).

## Erros comuns

"ERRO DE CONFIGURAÇÃO: variáveis ausentes" → o `.env` está incompleto; a mensagem lista exatamente quais faltam. "O Discord recusou o token" → token errado ou resetado; gere outro. Comandos não aparecem no Discord → confira o `DISCORD_GUILD_ID` e se o bot foi convidado com o escopo `applications.commands`. "A hospedagem recusou o token da API (HTTP 401/403)" → chave `ptlc_` errada, expirada, ou você usou uma Application key em vez de Client key. `/jogadores` sempre indisponível → a REST API não está habilitada no servidor ou o túnel/VPN caiu; teste com `curl -u admin:SENHA http://SEU_TUNEL:8212/v1/api/info`.

## Informações que você ainda precisa obter da hospedagem

Antes de rodar em produção, confirme com o suporte: qual painel controla o servidor de jogo e sua URL; se há API de cliente e como gerar a chave; o identificador do servidor na API; se é possível editar o `PalWorldSettings.ini` para habilitar a REST API; se há rede privada, allowlist de firewall ou outra forma segura de o bot acessar a porta 8212; se existe porta de query Steam (A2S) habilitada e qual é; e se há alguma política contra automação de start/stop (raríssimo, mas vale confirmar).

## Mensagem pronta para o suporte da hospedagem

> Olá! Tenho um servidor de Palworld com vocês e quero automatizar o gerenciamento dele com um bot próprio, usando apenas integrações oficiais. Poderiam me confirmar:
>
> 1. Qual sistema de painel gerencia o servidor de jogo (Pterodactyl, WISP, TCAdmin, AMP, painel próprio)? O cPanel que recebi controla o servidor de jogo ou é de outro serviço?
> 2. O painel oferece API para ligar/desligar/reiniciar o servidor e consultar o status? Como gero uma chave de API e onde encontro o identificador do meu servidor?
> 3. Existem webhooks ou tarefas agendadas no painel?
> 4. Há acesso SSH ao ambiente do servidor?
> 5. Posso editar o PalWorldSettings.ini para habilitar a REST API do Palworld (porta 8212)? Existe rede privada, firewall com allowlist de IP ou outra forma segura de acessá-la sem expor a porta publicamente?
> 6. Existe porta de query Steam (A2S) habilitada para consultar jogadores? Qual?
> 7. Há alguma restrição a desligar o servidor automaticamente quando estiver vazio?
>
> Obrigado!
