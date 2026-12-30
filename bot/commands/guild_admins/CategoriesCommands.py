import discord
from discord import app_commands
from discord.ext import commands


# ====================================================================
# INTERFACES VISUAIS (Views)
# ====================================================================
class ConfirmCategoryDeletionView(discord.ui.View):
    def __init__(self, category: discord.CategoryChannel, autor_id: int):
        super().__init__(timeout=60)
        self.category = category
        self.autor_id = autor_id

    # SEGURANÇA: Trava contra cliques de terceiros
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message("❌ Apenas quem executou o comando pode confirmar a exclusão.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Confirmar Exclusão", style=discord.ButtonStyle.red, emoji="💥")
    async def confirm_button(self, interaction: discord.Interaction, button: discord.Button):
        nome_categoria = self.category.name
        try:
            await self.category.delete(reason=f"Categoria apagada por {interaction.user.name}")
            await interaction.response.send_message(f"✅ A categoria **{nome_categoria}** foi pulverizada com sucesso!", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("❌ Não tenho permissões para apagar categorias neste servidor.", ephemeral=True)


# ====================================================================
# COMANDOS PRINCIPAIS
# ====================================================================
class CategoriesCommands(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # A Mágica de UX: Oculta o comando de membros comuns
    category_group = app_commands.Group(
        name="categoria", 
        description="Gerencie as categorias do servidor através desse comando!",
        default_permissions=discord.Permissions(manage_channels=True)
    )

    # ==============================================================================
    # CRIAR CATEGORIA
    # ==============================================================================
    @category_group.command(name='criar', description='📁 | Crie uma categoria diretamente do chat!')
    @app_commands.describe(name='Digite o nome da nova categoria.')
    @app_commands.checks.has_permissions(manage_channels=True)
    @app_commands.checks.bot_has_permissions(manage_channels=True)
    async def create_category(self, interaction: discord.Interaction, name: str):
        await interaction.response.defer(ephemeral=True)

        try:
            category = await interaction.guild.create_category(name=name, reason=f"Criada por {interaction.user.name}")

            embed = discord.Embed(
                title="✅ Categoria criada com sucesso!",
                description=f"A categoria {category.mention} está pronta para organizar os seus canais!",
                color=discord.Colour.brand_green()
            )
            interaction.extras["to_log_embed"] = embed
            await interaction.followup.send(embed=embed)
            
        except discord.Forbidden:
            await interaction.followup.send("❌ Não tenho permissão para criar categorias.")
        except discord.HTTPException:
            await interaction.followup.send("❌ Limite atingido! O servidor não comporta mais categorias.")

    # ==============================================================================
    # EDITAR CATEGORIA
    # ==============================================================================
    @category_group.command(name="editar", description="📁 | Edite o nome ou a posição de uma categoria!")
    @app_commands.describe(category="Selecione a categoria", name="Novo nome (Opcional)", position="Nova posição. Menor = Mais acima (Opcional)")
    @app_commands.checks.has_permissions(manage_channels=True)
    @app_commands.checks.bot_has_permissions(manage_channels=True)
    async def edit_category(self, interaction: discord.Interaction, category: discord.CategoryChannel, name: str = None, position: int = None):
        await interaction.response.defer(ephemeral=True)

        # Empacotamento Inteligente (Apenas o que foi modificado)
        edit_kwargs = {}
        relatorio = []
        
        if name:
            edit_kwargs['name'] = name
            relatorio.append(f"**Nome:** `{category.name}` ➔ `{name}`")
            
        # Utilizamos "is not None" porque a posição 0 é válida (topo do servidor)
        if position is not None:
            edit_kwargs['position'] = position
            relatorio.append(f"**Posição:** `{category.position}` ➔ `{position}`")

        if not edit_kwargs:
            return await interaction.followup.send("❌ Não informaste nada para editar! Preenche o `nome` ou a `posição`.", ephemeral=True)
        
        try:
            await category.edit(**edit_kwargs, reason=f"Editada por {interaction.user.name}")

            embed = discord.Embed(
                title="✅ Categoria editada com sucesso!",
                description="## Modificações aplicadas:\n" + "\n".join(relatorio),
                color=discord.Colour.brand_green()
            )
            interaction.extras["to_log_embed"] = embed
            await interaction.followup.send(embed=embed)
            
        except discord.Forbidden:
            await interaction.followup.send("❌ Não tenho permissão para editar categorias.")

    # ==============================================================================
    # APAGAR CATEGORIA (Comando Novo e Importante)
    # ==============================================================================
    @category_group.command(name="deletar", description="💥 | Apaga uma categoria do servidor")
    @app_commands.describe(category="A categoria que desejas destruir")
    @app_commands.checks.has_permissions(manage_channels=True)
    @app_commands.checks.bot_has_permissions(manage_channels=True)
    async def delete_category(self, interaction: discord.Interaction, category: discord.CategoryChannel):
        
        view = ConfirmCategoryDeletionView(category=category, autor_id=interaction.user.id)
        
        # Alerta crucial sobre o comportamento do Discord
        embed_aviso = discord.Embed(
            title="⚠️ AVISO: EXCLUSÃO DE CATEGORIA",
            description=f"Estás prestes a apagar a categoria **{category.name}**.\n\n-# 📌 **Nota do Sistema:** Se apagares esta categoria, os canais que estão dentro dela **NÃO** serão apagados! Eles ficarão soltos e amontoados no topo do servidor.\n\nTens a certeza que desejas continuar?",
            color=discord.Colour.red()
        )
        
        interaction.extras["to_log_embed"] = embed_aviso
        await interaction.response.send_message(embed=embed_aviso, view=view, ephemeral=True)


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Comandos de administração de CATEGORIAS carregados com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(CategoriesCommands(bot))