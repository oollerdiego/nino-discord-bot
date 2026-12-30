import discord
from discord import app_commands
from discord.ext import commands


class MessageContextMenu(commands.Cog): 
    """Sessão destinada aos Menus de Contexto (Botão Direito) em Mensagens"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        
        # Criamos o Menu de Contexto manualmente e ligamos à nossa função "resend"
        self.resend_menu = app_commands.ContextMenu(name='Reenviar mensagem', callback=self.resend)
        self.resend_menu.binding = self
        self.bot.tree.add_command(self.resend_menu)
        

    async def cog_unload(self):
        """Remove o menu de contexto quando a Cog for descarregada"""
        self.bot.tree.remove_command(self.resend_menu.name, type=self.resend_menu.type)


    # ==============================================================================
    # CALLBACK DO MENU DE MENSAGEM
    # ==============================================================================
    @app_commands.user_install()
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def resend(self, interaction: discord.Interaction, message: discord.Message):
        # Como o objetivo é "mostrar" a mensagem a outros, deixamos público (sem ephemeral)
        await interaction.response.defer()

        # Trava contra Loops
        if message.author == self.bot.user:
            return await interaction.followup.send("❌ Para evitar loops infinitos, não posso reenviar as minhas próprias mensagens!", ephemeral=True)

        # Trava contra Mensagens Vazias (ex: Eventos do servidor ou apenas ficheiros)
        if not message.content and not message.attachments and not message.embeds:
            return await interaction.followup.send("❌ Esta mensagem não tem conteúdo de texto ou imagem suportado para eu reenviar.", ephemeral=True)

        # Construção de um "Quote" (Citação) Profissional
        embed = discord.Embed(
            description=message.content,
            color=discord.Colour.blurple(),
            timestamp=message.created_at
        )
        
        # O avatar.url é seguro aqui porque o display_avatar é sempre gerado pelo Discord
        embed.set_author(name=message.author.display_name, icon_url=message.author.display_avatar.url)
        
        # Suporte a Imagens Anexadas (Pega a primeira imagem que encontrar)
        if message.attachments:
            for attachment in message.attachments:
                if attachment.content_type and attachment.content_type.startswith("image/"):
                    embed.set_image(url=attachment.url)
                    break 
        
        # Botão para saltar para a mensagem original
        view = discord.ui.View()
        view.add_item(discord.ui.Button(label="Ir para a Mensagem Original", url=message.jump_url, style=discord.ButtonStyle.link, emoji="🔗"))

        await interaction.followup.send(embed=embed, view=view)


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Menus de contexto de MENSAGENS carregados com Sucesso!")


async def setup(bot: commands.Bot):
    await bot.add_cog(MessageContextMenu(bot))