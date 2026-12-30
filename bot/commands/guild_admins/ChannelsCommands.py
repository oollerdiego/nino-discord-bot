import os

import discord
from discord import app_commands
from discord.ext import commands
import aiohttp
from dotenv import load_dotenv

load_dotenv()
url_minha_api = os.getenv("MINHA_API_URL")
token_minha_api = os.getenv("MINHA_API_TOKEN")

# ====================================================================
# INTERFACES VISUAIS (Views)
# ====================================================================
class ConfirmDeletionView(discord.ui.View):
    def __init__(self, channel: discord.abc.GuildChannel, autor_id: int):
        super().__init__(timeout=60)
        self.channel = channel
        self.autor_id = autor_id

    # SEGURANÇA: Impede que terceiros cliquem no botão
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message("❌ Apenas quem executou o comando pode confirmar a exclusão.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Confirmar Exclusão", style=discord.ButtonStyle.red, emoji="💥")
    async def confirm_button(self, interaction: discord.Interaction, button: discord.Button):
        nome_canal = self.channel.name
        try:
            await self.channel.delete(reason=f"Canal deletado por {interaction.user.name} - {interaction.user.id}")
            # Se o canal for apagado, a mensagem vai junto, mas tentamos responder se for outro canal
            if interaction.channel.id != self.channel.id:
                await interaction.response.send_message(f"✅ O canal **{nome_canal}** foi apagado com sucesso!", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("❌ Não tenho permissão para apagar este canal.", ephemeral=True)


# ====================================================================
# COMANDOS PRINCIPAIS
# ====================================================================
class ChannelsCommands(commands.Cog): 
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # A Mágica de UI: Oculta o grupo de quem não pode gerenciar canais
    channel_group = app_commands.Group(
        name="canal", 
        description="Gerencie os canais do servidor através desse comando!",
        default_permissions=discord.Permissions(manage_channels=True)
    )

    # ==============================================================================
    # REGISTROS (AUDITORIA)
    # ==============================================================================
    @channel_group.command(name="set-registros", description="Configura um canal de registros de auditoria para o Nino.")
    @app_commands.describe(channel="Selecione um canal, ou deixe vazio para remover")
    @app_commands.checks.has_permissions(manage_channels=True)
    @app_commands.checks.bot_has_permissions(manage_channels=True)
    async def set_channel_audit_log(self, interaction: discord.Interaction, channel: discord.TextChannel): # Adicionar o None depois para remoção
        await interaction.response.defer(ephemeral=True)
        async with aiohttp.ClientSession() as session:
                sending_data = {
                    "sid": interaction.guild.id,
                    "cid": channel.id
                }
                async with session.post(f"{url_minha_api}/nino/servidor/canal-registros", headers={"Authorization": token_minha_api}, json=sending_data) as response:
                    if response.status != 200:
                        return await interaction.followup.send(f"Erro ao enviar canal de registros ({response.status}). Se persistir, chame a equipe.", ephemeral=True)
                    
        # Se enviou um canal, guarda o ID. Se não enviou, guarda 0 (Remoção)
        channel_id = channel.id if channel else 0

        if channel:
            descricao = f"Perfeito! Um canal de registro foi definido com sucesso!\nAlterações do Nino SERÃO registradas em: {channel.mention}."
        else:
            descricao = "Okay! O canal de registro foi removido com sucesso!\nAs alterações do Nino NÃO serão mais registradas."

        embed = discord.Embed(
            title="Configuração de Registro Atualizada!",
            description=descricao,
            color=discord.Colour.brand_green()
        )
       
        interaction.extras["to_log_embed"] = embed
        await interaction.followup.send(embed=embed)

    # ==============================================================================
    # EDIÇÃO DE CANAL
    # ==============================================================================
    @channel_group.command(name='editar', description='🖌️| Edite o canal atual (Nome, descrição e mais!).')
    @app_commands.describe(channel='Canal a editar (Deixe vazio para o atual).', name='Novo nome.', topic='Novo tópico.', position="Nova posição.", nsfw="É NSFW?", slowmode="Modo lento (segundos).", category="Nova categoria.", sync_configs="Sincronizar permissões?", user_limit="Limite de utilizadores (Voz).")
    @app_commands.checks.has_permissions(manage_channels=True)
    @app_commands.checks.bot_has_permissions(manage_channels=True)
    async def edit_channel(
        self, interaction: discord.Interaction, 
        channel: discord.abc.GuildChannel = None, name: str = None, 
        topic: str = None, position: int = None, nsfw: bool = None, 
        slowmode: int = None, category: discord.CategoryChannel = None, 
        sync_configs: bool = None, user_limit: int = None
    ):
        await interaction.response.defer(ephemeral=True)
        channel = channel or interaction.channel

        # Empacotamento Inteligente (Apenas envia o que foi preenchido)
        edit_kwargs = {}
        linhas_relatorio = []

        if name:
            edit_kwargs['name'] = name.replace("-", "・").replace('|', '│')
            linhas_relatorio.append(f"**Nome:** {edit_kwargs['name']}")
        
        if topic is not None and isinstance(channel, (discord.TextChannel, discord.ForumChannel)):
            edit_kwargs['topic'] = topic.replace('<<', '\n')
            linhas_relatorio.append(f"**Tópico:** Alterado")
            
        if position is not None:
            edit_kwargs['position'] = position
            linhas_relatorio.append(f"**Posição:** {position}")
            
        if nsfw is not None:
            edit_kwargs['nsfw'] = nsfw
            linhas_relatorio.append(f"**NSFW:** {'Sim' if nsfw else 'Não'}")
            
        if slowmode is not None:
            edit_kwargs['slowmode_delay'] = slowmode
            linhas_relatorio.append(f"**Modo lento:** {slowmode}s")
            
        if category:
            edit_kwargs['category'] = category
            linhas_relatorio.append(f"**Categoria:** {category.mention}")
            
        if sync_configs is not None:
            edit_kwargs['sync_permissions'] = sync_configs
            linhas_relatorio.append(f"**Sincronizado:** {'Sim' if sync_configs else 'Não'}")
            
        if user_limit is not None and isinstance(channel, discord.VoiceChannel):
            edit_kwargs['user_limit'] = user_limit
            linhas_relatorio.append(f"**Limite (Voz):** {user_limit}")

        if not edit_kwargs:
            return await interaction.followup.send("❌ Não forneceste nenhuma informação para editar.")

        try:
            # Envia o pacote compactado diretamente para a API do Discord
            await channel.edit(**edit_kwargs)
            
            embed = discord.Embed(
                title="✅ Canal editado com sucesso!",
                description="## Alterações efetuadas:\n" + "\n".join(linhas_relatorio),
                color=discord.Colour.brand_green()
            )
            interaction.extras["to_log_embed"] = embed
            await interaction.followup.send(embed=embed)
            
        except discord.Forbidden:
            await interaction.followup.send("❌ Não tenho permissões suficientes para editar este canal.")

    # ==============================================================================
    # DELETAR CANAL
    # ==============================================================================
    @channel_group.command(name="deletar", description="💥 | Apaga o canal atual ou selecionado")
    @app_commands.checks.has_permissions(manage_channels=True)
    @app_commands.checks.bot_has_permissions(manage_channels=True)
    async def delete_channel(self, interaction: discord.Interaction):
        # Chama a classe segura construída fora do comando
        view = ConfirmDeletionView(channel=interaction.channel, autor_id=interaction.user.id)

        embed_aviso = discord.Embed(
            title="⚠️ ATENÇÃO: AÇÃO IRREVERSÍVEL",
            description=f"O canal {interaction.channel.mention} (`{interaction.channel.id}`) será **destruído permanentemente** se prosseguires.\n\nTens a certeza que desejas continuar?",
            color=discord.Colour.red()
        )
        
        interaction.extras["to_log_embed"] = embed_aviso
        await interaction.response.send_message(embed=embed_aviso, view=view, ephemeral=True)

    # ==============================================================================
    # CRIAR CANAL
    # ==============================================================================
    @channel_group.command(name='criar', description='🆕 | Crie um canal diretamente do chat')
    @app_commands.describe(name='Nome do canal.', channel_type="Tipo do canal", topic="Tópico (Apenas Texto).", category='Categoria destino.')
    @app_commands.choices(channel_type=[
        app_commands.Choice(name="Texto", value=1),
        app_commands.Choice(name="Voz", value=2),
    ])
    @app_commands.checks.has_permissions(manage_channels=True)
    @app_commands.checks.bot_has_permissions(manage_channels=True)
    async def create_channel(self, interaction: discord.Interaction, name: str, channel_type: app_commands.Choice[int], topic: str = None, category: discord.CategoryChannel = None):
        await interaction.response.defer(ephemeral=True)

        name = name.replace("-", "・").replace(' ', '-').replace('|', '│').lower()
        cat = category or interaction.guild

        try:
            if channel_type.value == 1:
                topic_formatado = topic.replace('<<', '\n') if topic else None
                channel = await cat.create_text_channel(name=name, topic=topic_formatado)
            else:
                channel = await cat.create_voice_channel(name=name)
        
            embed = discord.Embed(
                title="Canal criado com sucesso!",
                description=f"O canal {channel.mention} está pronto para uso!",
                color=discord.Colour.brand_green()
            )
            
            interaction.extras["to_log_embed"] = embed
            await interaction.followup.send(embed=embed)
            await channel.send(f"{interaction.user.mention} o canal foi criado com sucesso!")
            
        except discord.HTTPException:
            await interaction.followup.send("❌ Erro ao criar canal. Pode ser que a categoria já tenha atingido o limite de 50 canais.")


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Comandos de administração de CANAIS carregados com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(ChannelsCommands(bot))