import discord
from discord import app_commands

# ====================================================================
# DICIONÁRIO GLOBAL DE TRADUÇÕES
# ====================================================================
TRADUCOES_PERMISSOES = {
    "create_instant_invite": "Criar Convite",
    "kick_members": "Expulsar Membros",
    "ban_members": "Banir Membros",
    "administrator": "Administrador",
    "manage_channels": "Gerenciar Canais",
    "manage_guild": "Gerenciar Servidor",
    "add_reactions": "Adicionar Reações",
    "view_audit_log": "Ver Registro de Auditoria",
    "priority_speaker": "Voz Prioritária",
    "stream": "Vídeo",
    "view_channel": "Ver Canais",
    "send_messages": "Enviar Mensagens",
    "send_tts_messages": "Enviar Mensagens Texto-para-voz",
    "manage_messages": "Gerenciar Mensagens",
    "embed_links": "Inserir Links",
    "attach_files": "Anexar Arquivos",
    "read_message_history": "Ler Histórico de Mensagens",
    "mention_everyone": "Mencionar Everyone",
    "use_external_emojis": "Usar Emojis Externos",
    "view_guild_insights": "Ver Análise do Servidor",
    "connect": "Conectar",
    "speak": "Falar",
    "mute_members": "Silenciar Membros",
    "deafen_members": "Ensurdecer Membros",
    "move_members": "Mover Membros",
    "use_vad": "Definir Status do Canal de Voz",
    "change_nickname": "Alterar Apelido",
    "manage_nicknames": "Gerenciar Apelidos",
    "manage_roles": "Gerenciar Cargos",
    "manage_webhooks": "Gerenciar Webhooks",
    "manage_guild_expressions": "Gerenciar Expressões",
    "use_application_commands": "Usar Comandos de Aplicativo",
    "request_to_speak": "Pedir para Falar",
    "manage_events": "Gerenciar Eventos",
    "manage_threads": "Gerenciar Tópicos e Postagens",
    "create_public_threads": "Criar Tópicos Públicos",
    "create_private_threads": "Criar Tópicos Privados",
    "use_external_stickers": "Usar Figurinhas Externas",
    "send_messages_in_threads": "Enviar Mensagens em Tópicos e Postagens",
    "use_embedded_activities": "Usar Atividades",
    "moderate_members": "Membros de Castigo (Timeout)",
    "use_soundboard": "Usar Efeitos Sonoros",
    "create_guild_expressions": "Criar Expressões",
    "create_events": "Criar Eventos",
    "use_external_sounds": "Usar Sons Externos",
    "send_voice_messages": "Enviar Mensagens de Voz",
    "send_polls": "Criar Enquetes",
    "use_external_apps": "Utilizar Aplicativos Externos",
    "pin_messages": "Fixar Mensagens",
    "bypass_slowmode": "Ignorar Modo Lento",
}


# ====================================================================
# CLASSES DE ERRO E EMBEDS
# ====================================================================
class OriginBanned(app_commands.CheckFailure):
    def __init__(self, reason, ban_date):
        self.reason = reason
        self.ban_date = ban_date

class CommandErrorBanned():
    def __init__(self, reason, ban_date):
        self.reason = reason
        self.ban_date = ban_date
    
    def embed(self):
        """Monta a embed de aviso para usuários banidos"""
        embed = discord.Embed(
            title="<:IconBanRed:0> BANIDO!",
            description=f"Você ou o servidor está banido. Não poderei seguir com seu comando.\n**Motivo:** {self.reason}.\n**Data:** {self.ban_date}",
            color=discord.Colour.red()
        )
        embed.set_footer(text="Entre em contato caso acredite que seja um erro.")
        return embed


class CommandsErrorUserPermission():
    def __init__(self, missing_permission):
        # Usa o dicionário global para traduzir a permissão
        self.perm_traduzida = TRADUCOES_PERMISSOES.get(missing_permission, missing_permission)
        self.title = "<:PermissionElevated:0> SEM PERMISSÃO"
        self.description = f"Foi mal, mas você não tem permissão para isso. Você precisa da permissão **{self.perm_traduzida}** habilitada."

    def embed(self):
        # Retorna o embed diretamente, economizando linhas
        return discord.Embed(
            title=self.title,
            description=self.description,
            color=discord.Colour.red()
        )


class CommandsErrorAppPermission():
    def __init__(self, missing_permission):
        # Usa o mesmo dicionário global da classe de cima!
        self.perm_traduzida = TRADUCOES_PERMISSOES.get(missing_permission, missing_permission)
        self.title = "<:PermissionElevated:0> SEM PERMISSÃO"
        self.description = f"Foi mal, mas o **App** não tem permissão para isso. Ele precisa da permissão **{self.perm_traduzida}** habilitada. Peça ao dono ou algum administrador para revisar e aplicar essa permissão."

    def embed(self):
        return discord.Embed(
            title=self.title,
            description=self.description,
            color=discord.Colour.red()
        )
    
    
class CommandUnavailable(app_commands.AppCommandError):
    def __init__(self):
        self.title = "<:status_idle:0> COMANDO SOB MANUTENÇÃO"
        self.description = "Desculpe, mas este comando ou recurso está sob manutenção. Em breve deve retornar, fique atento aos canais de comunicação para mais detalhes."
        super().__init__(self.description)
        
    def embed(self):
        return discord.Embed(
            title=self.title,
            description=self.description,
            color=discord.Colour.red()
        )