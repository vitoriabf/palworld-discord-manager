"""Todas as mensagens visíveis aos usuários, num lugar só.

Facilita traduzir, ajustar o tom, e garante consistência de emoji/estilo.
"""

NO_PERMISSION = "🚫 Você não tem permissão para usar este comando."
WRONG_CHANNEL = "🚫 Este comando só pode ser usado no canal autorizado."

STARTING = "🟡 O servidor está sendo iniciado por {user}. Avisarei quando estiver pronto!"
ALREADY_ONLINE = "🟢 O servidor já está online!\nEndereço: `{address}`"
ALREADY_STARTING = "🟡 O servidor já está iniciando. Aguarde alguns instantes."
STOPPING_NOW = "🔻 O servidor está desligando agora. Tente novamente em instantes."
HOSTING_ERROR = (
    "❌ Não consegui falar com a hospedagem agora. "
    "Tente novamente em alguns minutos; o problema foi registrado nos logs."
)

STOP_STARTED = "🔻 Desligando o servidor... os jogadores foram avisados e o mundo será salvo."
STOPPED = "🔴 Servidor desligado com sucesso."
ALREADY_OFF = "🔴 O servidor já está desligado.\nUse `/ligar` para iniciá-lo."

RESTARTING = "🔄 Reiniciando o servidor... avisarei quando estiver online novamente."
BUSY = "⏳ O servidor está no meio de outra operação. Aguarde ela terminar."

RATE_LIMITED = "🐢 Calma! Aguarde alguns segundos antes de repetir esse comando."

STATUS_TEMPLATE = (
    "{emoji} **Status do servidor**\n"
    "Estado: **{state_label}**\n"
    "Endereço: `{address}`\n"
    "{players_line}"
    "{uptime_line}"
    "{maintenance_line}"
)

STATE_LABELS = {
    "OFFLINE": ("🔴", "Desligado — use `/ligar`"),
    "STARTING": ("🟡", "Iniciando..."),
    "ONLINE": ("🟢", "Online"),
    "EMPTY_COUNTDOWN": ("🌙", "Online (vazio — desligamento automático em contagem)"),
    "STOPPING": ("🔻", "Desligando..."),
    "RESTARTING": ("🔄", "Reiniciando..."),
    "ERROR": ("⚠️", "Erro — verifique os logs"),
}

PLAYERS_NONE = "👥 Nenhum jogador online no momento.\n🕐 Consulta feita às {time}."
PLAYERS_LIST = "👥 **{count} jogador(es) online:**\n{names}\n🕐 Consulta feita às {time}."
PLAYERS_UNAVAILABLE = (
    "⚠️ Não foi possível consultar os jogadores agora "
    "(o servidor pode estar desligado ou a API indisponível)."
)
