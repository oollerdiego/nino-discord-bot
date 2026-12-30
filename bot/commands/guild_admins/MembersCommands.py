import re
import datetime

import discord
from discord import app_commands
from discord.ext import commands


# ====================================================================
# COMANDOS PRINCIPAIS
# ====================================================================
class MembersCommands(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    mod_member_group = app_commands.Group(name="member", description="Gerencie os membros através deste comando!")

    # ==============================================================================
    # VERIFICAÇÃO DE HIERARQUIA (Reutilizável / DRY)
    # ==============================================================================
    def _verificar_hierarquia(self, interaction: discord.Interaction, member: discord.Member) -> bool | str:
        """Verifica se o usuário e o bot possuem cargo suficiente para punir o membro."""
        if member.id == interaction.guild.owner_id:
            return "Não é possível aplicar punições ao dono do servidor!"
        if interaction.user.id != interaction.guild.owner_id and member.top_role >= interaction.user.top_role:
            return "Você não pode punir alguém com um cargo igual ou superior ao seu."
        if member.top_role >= interaction.guild.me.top_role:
            return "O meu cargo está abaixo do cargo desse membro! Suba o meu cargo nas configurações."
        return True
    

    @app_commands.command(name="historico_timeout", description="📋 | Busca os timeouts recentes de um membro direto do Log do Discord.")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.checks.has_permissions(moderate_members=True)
    @app_commands.checks.bot_has_permissions(moderate_members=True)
    async def view_timeouts(self, interaction: discord.Interaction, membro: discord.Member):
        
        await interaction.response.defer()

        registos = []
        
        try:
            # Pede ao Discord apenas os eventos de "Atualização de Membro"
            async for entry in interaction.guild.audit_logs(action=discord.AuditLogAction.member_update, limit=150):
                
                if entry.target.id == membro.id:
                    
                    # O Discord regista várias coisas em 'member_update' (mudança de nick, cargo, etc) > Temos que verificar se o que mudou foi o 'timed_out_until' (Até quando está silenciado).
                    if getattr(entry.after, 'timed_out_until', None) and getattr(entry.before, 'timed_out_until', None) != getattr(entry.after, 'timed_out_until', None):
                        
                        motivo = entry.reason or "Sem motivo especificado pelos moderadores."
                        moderador = entry.user
                        data = entry.created_at.strftime("%d/%m/%Y às %H:%M")
                        
                        registos.append((data, moderador, motivo))

                        # Para de procurar quando acha os 5 últimos > Relação com cota de API
                        if len(registos) >= 5:
                            break
                            
        except discord.Forbidden:
            return await interaction.followup.send("❌ Não tenho permissão para ler o Registo de Auditoria do servidor.")
        except Exception as e:
            return await interaction.followup.send(f"❌ Ocorreu um erro ao ler a API...")

        # Resposta caso não encontre nada
        if not registos:
            return await interaction.followup.send(f"✅ Nenhum timeout recente encontrado para {membro.mention} nos registos do servidor (Últimos 90 dias).")

        # Montagem Visual
        embed = discord.Embed(
            title=f"📋 Histórico de Punições (Nativo): {membro.display_name}",
            description="Últimos timeouts recuperados diretamente do Log do Discord:",
            color=discord.Color.yellow()
        )

        for data, mod, motivo in registos:
            embed.add_field(
                name=f"📅 {data}",
                value=f"**Motivo:** {motivo}\n**Moderador:** {mod.mention}",
                inline=False
            )

        await interaction.followup.send(embed=embed)


    # ==============================================================================
    # ALTERAR APELIDO
    # ==============================================================================
    @mod_member_group.command(name='nick', description='🎭 | Altera o teu apelido ou de outro usuário')
    @app_commands.describe(member='Usuário cujo nick será alterado', new_nick='Novo nick (Deixe vazio para resetar)')
    @app_commands.default_permissions(manage_nicknames=True) # Esconde visualmente
    @app_commands.checks.has_permissions(manage_nicknames=True)
    @app_commands.checks.bot_has_permissions(manage_nicknames=True)
    async def user_change_nick(self, interaction: discord.Interaction, member: discord.Member = None, new_nick: app_commands.Range[str, 1, 32] = None):
        await interaction.response.defer(ephemeral=True)

        member = member or interaction.user

        hierarquia_ok = self._verificar_hierarquia(interaction, member)
        if hierarquia_ok is not True and member != interaction.user:
            return await interaction.followup.send(f"❌ {hierarquia_ok}", ephemeral=True)

        member_old_nick = member.display_name

        await member.edit(nick=new_nick)
        
        if not new_nick:
            embed = discord.Embed(
                title="Nick redefinido com sucesso!",
                description=f"O apelido de {member.mention} foi removido e voltou ao original.",
                color=discord.Colour.brand_green()
            )
        else:
            embed = discord.Embed(
                title="Nick alterado com sucesso!",
                description=f"O apelido de **{member_old_nick}** foi alterado para {member.mention}.",
                color=discord.Colour.brand_green()
            )
        
        interaction.extras["to_log_embed"] = embed
        await interaction.followup.send(embed=embed)

    # ==============================================================================
    # EXPULSAR MEMBRO (KICK)
    # ==============================================================================
    @mod_member_group.command(name='expulsar', description='👢 | Expulsa um usuário do servidor.')
    @app_commands.describe(user="Usuário a ser expulso", delete_messages="Apaga mensagens do usuário", reason="Motivo da expulsão")
    @app_commands.choices(delete_messages=[
        discord.app_commands.Choice(name="Nenhuma mensagem", value=1),
        discord.app_commands.Choice(name="Última hora", value=2),
        discord.app_commands.Choice(name="Últimas 6 horas", value=3),
        discord.app_commands.Choice(name="Últimas 12 horas", value=4),
        discord.app_commands.Choice(name="Últimas 24 horas", value=5),
        discord.app_commands.Choice(name="Últimos 3 dias", value=6),
        discord.app_commands.Choice(name="Últimos 7 dias", value=7),
    ])
    @app_commands.default_permissions(kick_members=True) # Esconde visualmente
    @app_commands.checks.has_permissions(kick_members=True)
    @app_commands.checks.bot_has_permissions(kick_members=True)
    async def user_kick(self, interaction: discord.Interaction, user: discord.Member, delete_messages: discord.app_commands.Choice[int] = None, reason: str = "Sem motivo especificado."):
        await interaction.response.defer(ephemeral=True)

        hierarquia_ok = self._verificar_hierarquia(interaction, user)
        if hierarquia_ok is not True:
            return await interaction.followup.send(f"❌ {hierarquia_ok}")

        # Salva as informações antes de expulsar (pois o objeto Member é destruído depois)
        user_name, user_id, user_avatar = user.name, user.id, user.display_avatar.url

        await user.kick(reason=reason)

        # Mapeamento limpo de tempo para o Purge Manual
        mapa_segundos = {2: 3600, 3: 21600, 4: 43200, 5: 86400, 6: 259200, 7: 604800}
        
        if delete_messages and delete_messages.value > 1:
            segundos = mapa_segundos[delete_messages.value]
            # O Relógio nativo do Discord (substitui o pytz)
            limite_tempo = discord.utils.utcnow() - datetime.timedelta(seconds=segundos)

            # Purge Otimizado (Apenas em canais permitidos e limitando a carga)
            for ch in interaction.guild.text_channels:
                perms = ch.permissions_for(interaction.guild.me)
                if perms.read_message_history and perms.manage_messages:
                    try:
                        await ch.purge(limit=100, check=lambda m: m.author.id == user_id and m.created_at >= limite_tempo, bulk=True)
                    except discord.HTTPException:
                        continue # Se der erro num canal, ignora e segue a vida

        embed = discord.Embed(title='👢 Usuário expulso!', color=0xaf0000, timestamp=discord.utils.utcnow())
        embed.add_field(name="Usuário:", value=f"{user_name}", inline=True)
        embed.add_field(name='ID:', value=user_id, inline=True)
        embed.add_field(name='Quem expulsou:', value=interaction.user.mention, inline=False)
        embed.add_field(name='Motivo:', value=reason, inline=True)
        embed.add_field(name='Apagou Mensagens:', value=delete_messages.name if delete_messages else "Nenhuma", inline=False)
        embed.set_thumbnail(url=user_avatar)

        interaction.extras["to_log_embed"] = embed
        await interaction.followup.send(embed=embed)

    # ==============================================================================
    # BANIR MEMBRO (BAN)
    # ==============================================================================
    @mod_member_group.command(name='banir', description='🥊 | Bane um usuário do servidor.')
    @app_commands.describe(user="Usuário a ser banido", delete_messages="Apagar mensagens", reason="Motivo do banimento")
    @app_commands.choices(delete_messages=[
        discord.app_commands.Choice(name="Nenhuma", value=1),
        discord.app_commands.Choice(name="1 Hora", value=2),
        discord.app_commands.Choice(name="6 Horas", value=3),
        discord.app_commands.Choice(name="12 Horas", value=4),
        discord.app_commands.Choice(name="24 Horas", value=5),
        discord.app_commands.Choice(name="3 Dias", value=6),
        discord.app_commands.Choice(name="7 Dias", value=7),
    ])
    @app_commands.default_permissions(ban_members=True) # Esconde visualmente
    @app_commands.checks.has_permissions(ban_members=True)
    @app_commands.checks.bot_has_permissions(ban_members=True)
    async def user_ban(self, interaction: discord.Interaction, user: discord.Member, delete_messages: discord.app_commands.Choice[int], reason: str = "Sem motivo especificado."):
        await interaction.response.defer(ephemeral=True)

        hierarquia_ok = self._verificar_hierarquia(interaction, user)
        if hierarquia_ok is not True:
            return await interaction.followup.send(f"❌ {hierarquia_ok}")

        user_name, user_id, user_avatar = user.name, user.id, user.display_avatar.url

        # A API moderna do Discord usa apenas "delete_message_seconds" para todos os prazos
        mapa_segundos = {1: 0, 2: 3600, 3: 21600, 4: 43200, 5: 86400, 6: 259200, 7: 604800}
        segundos_para_apagar = mapa_segundos[delete_messages.value]

        await user.ban(reason=reason, delete_message_seconds=segundos_para_apagar)

        embed = discord.Embed(title='🥊 Usuário banido!', color=0xaf0000, timestamp=discord.utils.utcnow())
        embed.add_field(name="Usuário:", value=f"{user_name}", inline=True)
        embed.add_field(name='ID:', value=user_id, inline=True)
        embed.add_field(name='Quem baniu:', value=interaction.user.mention, inline=True)
        embed.add_field(name='Motivo:', value=reason, inline=False)
        embed.add_field(name='Mensagens apagadas:', value=delete_messages.name, inline=True)
        embed.set_thumbnail(url=user_avatar)

        interaction.extras["to_log_embed"] = embed
        await interaction.followup.send(embed=embed)

    # ==============================================================================
    # DESBANIR MEMBRO (UNBAN)
    # ==============================================================================
    @mod_member_group.command(name="unban", description="👮 | Desbane um usuário do servidor")
    @app_commands.describe(user_id="ID ou Menção do usuário para ser desbanido.", reason="Motivo da anistia")
    @app_commands.default_permissions(ban_members=True) # Esconde visualmente
    @app_commands.checks.has_permissions(ban_members=True)
    @app_commands.checks.bot_has_permissions(ban_members=True)
    async def user_unban(self, interaction: discord.Interaction, user_id: str, reason: str = "Sem motivo especificado."):
        await interaction.response.defer(ephemeral=True)

        # Extração inteligente via REGEX: Funciona se o admin digitar o ID puro ou mencionar com <@>
        match = re.search(r'\d+', user_id)
        if not match:
            return await interaction.followup.send("❌ Formato de ID inválido.")
        
        uid = int(match.group())

        try:
            # O bot procura o usuário nas profundezas do Discord, mesmo que ele não esteja no servidor
            user = await self.bot.fetch_user(uid)
            await interaction.guild.unban(user, reason=reason)
            
            embed = discord.Embed(
                title="Usuário desbanido com sucesso!",
                description=f"O usuário {user.mention} foi desbanido.\n### Motivo do unban:\n- {reason}",
                color=discord.Colour.yellow()
            )
            interaction.extras["to_log_embed"] = embed
            await interaction.followup.send(embed=embed)

        except discord.NotFound:
            await interaction.followup.send("❌ Usuário não encontrado no Discord. Reveja o ID.")
        except discord.errors.Forbidden:
            await interaction.followup.send("❌ Não tenho permissão para desbanir este usuário.")
        except discord.HTTPException: # Antigo erro de banimento desconhecido (NotFound) era enganoso aqui
            await interaction.followup.send("❌ Este usuário não está na lista de banidos do servidor.")


    # ==============================================================================
    # ESCUDO DE ERROS DO SISTEMA
    # ==============================================================================
    async def cog_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        """Captura os erros gerados por qualquer comando deste arquivo (Ex: Falta de permissão do BOT)"""
        if isinstance(error, app_commands.BotMissingPermissions):
            msg = f"❌ Faltam-me permissões no servidor para executar este comando: `{', '.join(error.missing_permissions)}`"
            if not interaction.response.is_done():
                await interaction.response.send_message(msg, ephemeral=True)
            else:
                await interaction.followup.send(msg, ephemeral=True)
        else:
            print(f"Erro no módulo de Membros: {error}")


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Comandos de administração de MEMBROS carregados com sucesso!")

    
async def setup(bot: commands.Bot):
    await bot.add_cog(MembersCommands(bot))