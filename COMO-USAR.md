# 🎮 Como usar o bot no Discord

Guia para os **jogadores** do servidor. Para instalar ou configurar o bot, veja o [README](README.md).

O servidor de Palworld **liga e desliga sozinho** para economizar recursos. Quem controla tudo é o bot, direto pelo Discord, com comandos de barra (digite `/` no chat para ver a lista).

---

## 📜 Comandos

| Comando | O que faz | Quem pode usar |
|---|---|---|
| `/ligar` | Liga o servidor e avisa quando estiver pronto para conectar | Cargo **Palworld** ou administradores |
| `/status` | Mostra o estado do servidor, o endereço de conexão e o tempo ligado | Todos os membros |
| `/jogadores` | Lista quem está online (nome e nível) | Todos, no canal autorizado |
| `/desligar` | Avisa os jogadores, salva o mundo e desliga | Somente administradores |
| `/reiniciar` | Avisa os jogadores, salva o mundo e reinicia | Somente administradores |

> Se você usar um comando sem permissão, a resposta aparece **só para você** (mensagem efêmera).

---

## 🕹️ Como jogar

1. Use **`/status`** para ver se o servidor já está ligado.
2. Se estiver desligado, use **`/ligar`**.
3. Aguarde a mensagem 🟢 do bot avisando que está pronto. Isso leva de **1 a 3 minutos**, porque o jogo precisa carregar o mundo.
4. Conecte no Palworld pelo endereço que o bot mostrar (também aparece no `/status`).

---

## 🚦 O que cada estado significa

| Estado | Significado |
|---|---|
| 🔴 **Desligado** | Servidor parado. Use `/ligar` para iniciar. |
| 🟡 **Iniciando** | Servidor subindo. Aguarde o aviso de pronto. |
| 🟢 **Online** | Pronto para jogar. |
| 🌙 **Online (vazio)** | Ninguém conectado; contagem de desligamento automático em andamento. |
| 🔻 **Desligando** | Mundo sendo salvo e servidor sendo desligado. |
| 🔄 **Reiniciando** | Reinício em andamento; o bot avisa quando voltar. |
| ⚠️ **Erro** | Algo deu errado. Avise um administrador. |

---

## 🌙 Desligamento automático

Quando o servidor fica **15 minutos sem nenhum jogador online**, o bot:

1. 💾 salva o mundo;
2. 🔴 desliga o servidor;
3. 📝 registra tudo no canal de logs.

Isso é **normal e proposital**. Nada é perdido: o mundo é sempre salvo antes de desligar. Para jogar de novo, basta usar `/ligar`.

O bot é cuidadoso antes de desligar:

- confere várias vezes seguidas que o servidor está realmente vazio;
- faz uma última verificação imediatamente antes de desligar;
- **nunca desliga** se não conseguir confirmar quantos jogadores estão online;
- cancela a contagem assim que alguém entra.

---

## ❓ Perguntas frequentes

**Usei `/ligar` e nada aconteceu.**
O servidor leva de 1 a 3 minutos para carregar. Aguarde a mensagem 🟢. Se aparecer erro, tente novamente em alguns minutos.

**Não consigo usar `/ligar`.**
Você precisa do cargo **Palworld**. Peça a um administrador.

**O bot disse que o comando só funciona no canal autorizado.**
O `/jogadores` só pode ser usado no canal configurado para o bot.

**O servidor caiu enquanto eu jogava. Foi o bot?**
Não. O desligamento automático só acontece com o servidor vazio. Se caiu com gente jogando, avise um administrador.

**Perdi progresso com o desligamento automático?**
Não. O mundo é salvo antes de todo desligamento.

**Saí para jantar e o servidor desligou.**
Depois de 15 minutos vazio, ele desliga. É só usar `/ligar` quando voltar.

**Os comandos não aparecem quando digito `/`.**
Reinicie o aplicativo do Discord. Se continuar, avise um administrador.

---

## 🔒 Privacidade

O bot mostra apenas **nome e nível** dos jogadores. Steam ID, endereço IP e outros dados privados nunca são publicados no Discord.
