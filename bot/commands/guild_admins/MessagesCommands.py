import discord
from discord import app_commands
from discord.ext import commands


# ====================================================================
# COMANDOS PRINCIPAIS
# ====================================================================
class MessagesCommands(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # A Mágica: Esconde todo este grupo de quem não tem permissão de gerir mensagens!
    messages_group = app_commands.Group(
        name='mensagens', 
        description='Gerencie as mensagens do servidor com este grupo.',
        default_permissions=discord.Permissions(manage_messages=True)
    )

    @messages_group.command(name="apagar", description="🧹 | Apague conjuntos de mensagens num canal ou no servidor inteiro.")
    @app_commands.describe(
        quantity="Quantidade de mensagens a analisar (Entre 1 e 200)", 
        user="Apagar APENAS mensagens deste utilizador?", 
        ignore_pinned="Ignorar mensagens fixadas? (Padrão: Sim)", 
        message_to_delete="Texto exato da mensagem a apagar (Opcional)", 
        around_the_server="Procurar em todos os canais do servidor?"
    )
    @app_commands.checks.has_permissions(manage_messages=True, read_message_history=True)
    @app_commands.checks.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def delete_message_sequence(
        self, 
        interaction: discord.Interaction, 
        # Validação Nativa: O Discord impede o utilizador de enviar números fora deste intervalo!
        quantity: app_commands.Range[int, 1, 200], 
        user: discord.Member = None, 
        ignore_pinned: bool = True, 
        message_to_delete: str = None, 
        around_the_server: bool = False
    ):
        await interaction.response.defer(ephemeral=True)

        # Regra de filtragem de mensagens
        def check_message(msg: discord.Message):
            if ignore_pinned and msg.pinned:
                return False
            if user and msg.author != user:
                return False
            if message_to_delete and msg.content != message_to_delete:
                return False
            return True

        total_deleted = 0

        # Gerador inteligente para procurar os canais corretos
        def iter_channels():
            if around_the_server:
                # O interaction.guild.channels já traz todos os canais do servidor
                for ch in interaction.guild.channels:
                    # Filtra apenas os canais que têm chat de texto
                    if isinstance(ch, (discord.TextChannel, discord.VoiceChannel, discord.StageChannel, discord.Thread)):
                        perms = ch.permissions_for(interaction.guild.me)
                        if perms.read_message_history and perms.manage_messages:
                            yield ch
            else:
                yield interaction.channel

        # Varredura e exclusão
        for channel in iter_channels():
            try:
                # O comando purge já faz a filtragem e exclusão em massa com segurança
                deleted = await channel.purge(limit=quantity, check=check_message, bulk=True)
                total_deleted += len(deleted)
            except (discord.Forbidden, discord.HTTPException):
                # Se o bot esbarrar num canal trancado pela gestão do Discord, ele ignora e passa ao próximo
                continue

        # Relatório Final
        embed = discord.Embed(
            title="Ação de Limpeza Concluída",
            description=f"🗑️ Total apagado: **{total_deleted}** mensagens",
            color=discord.Color.blurple()
        )
        embed.add_field(name="Executor", value=interaction.user.mention)
        
        # Adiciona a informação visual do filtro aplicado
        filtros = []
        if user: filtros.append(f"Usuário: {user.mention}")
        if message_to_delete: filtros.append(f"Texto: '{message_to_delete}'")
        if around_the_server: filtros.append("Alcance: Servidor Inteiro")
        
        if filtros:
            embed.add_field(name="Filtros Aplicados", value="\n".join(filtros), inline=False)

        interaction.extras["to_log_embed"] = embed
        await interaction.followup.send(embed=embed, ephemeral=True)


    @delete_message_sequence.error
    async def apagar_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        # Trata o erro caso o BOT não tenha permissão de gerir mensagens no servidor
        if isinstance(error, app_commands.BotMissingPermissions):
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ O meu cargo não tem permissão para **Gerir Mensagens** ou **Ler Histórico** neste canal!", ephemeral=True)
            else:
                await interaction.followup.send("❌ O meu cargo não tem permissão para **Gerir Mensagens** ou **Ler Histórico** neste canal!", ephemeral=True)


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Comandos de administração de MENSAGENS carregados com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(MessagesCommands(bot))