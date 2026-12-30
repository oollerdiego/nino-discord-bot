import discord
from discord import app_commands
from discord.ext import commands

from lib.functions import MontagemDoPerfil


class UserContextMenu(commands.Cog): 
    """Sessão destinada aos Menus de Contexto (Botão Direito) em Usuários"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot

        # Construção e injeção dos Menus na árvore do Discord
        self.see_profile = app_commands.ContextMenu(name='Ver perfil', callback=self.user_infos)
        self.see_avatar = app_commands.ContextMenu(name="Ver avatar", callback=self.pick_avatar)

        self.see_profile.binding = self
        self.see_avatar.binding = self
        
        self.bot.tree.add_command(self.see_profile)
        self.bot.tree.add_command(self.see_avatar)


    async def cog_unload(self):
        """Remove os menus de contexto da árvore quando a Cog for descarregada (Evita duplicação)"""
        self.bot.tree.remove_command(self.see_profile.name, type=self.see_profile.type)
        self.bot.tree.remove_command(self.see_avatar.name, type=self.see_avatar.type)


    # ==============================================================================
    # CALLBACKS DOS MENUS
    # ==============================================================================
    async def user_infos(self, interaction: discord.Interaction, user: discord.User):
        # Efémero para não poluir o chat público
        await interaction.response.defer(ephemeral=True)

        alvo = user or interaction.user
            
        # CORREÇÃO CRÍTICA AQUI: user_trigger deve ser quem clicou (interaction.user)
        perfil = await MontagemDoPerfil.UserProfile.user_profile_get_data(
            user=alvo, 
            user_trigger=interaction.user, 
            bot=self.bot
        )
            
        await interaction.followup.send(view=perfil)


    async def pick_avatar(self, interaction: discord.Interaction, member: discord.User):
        await interaction.response.defer(ephemeral=True)

        embed = discord.Embed(
            title="",
            description=f"**🖼 | AVATAR DE {member.mention}**",
            color=discord.Colour.random(),
        )
        
        # Proteção contra o objeto Asset do Discord
        if member.display_avatar:
            embed.set_image(url=member.display_avatar.url)

        await interaction.followup.send("### *AVATAR DE MEMBRO*", embed=embed)


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Menus de contexto de USUÁRIOS carregados com sucesso!")


async def setup(bot: commands.Bot):
    await bot.add_cog(UserContextMenu(bot))