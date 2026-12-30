# ====================================================================
# Bibliotecas Nativas
# ====================================================================
import re

# ====================================================================
# Bibliotecas de Terceiros (PIP)
# ====================================================================
import discord
from discord import app_commands
from discord.ext import commands


# ====================================================================
# INTERFACES V2 (LayoutView)
# ====================================================================
class MenuEdicaoCargo(discord.ui.LayoutView):
    def __init__(self, role: discord.Role):
        super().__init__(timeout=180)
        self.role = role

        # Construção da interface visual V2
        container = discord.ui.Container(
            
            discord.ui.TextDisplay(content=f"## ⚙️ Editando Cargo: {self.role.name}"),
            discord.ui.TextDisplay(content=f"-# ID: {self.role.id} • Cor atual: {self.role.color}"),
            discord.ui.TextDisplay(content=f"**📌 Separado dos demais (Hoist):** {'Sim' if self.role.hoist else 'Não'}"),
            discord.ui.TextDisplay(content=f"**🔔 Mencionável por todos:** {'Sim' if self.role.mentionable else 'Não'}"),
            discord.ui.TextDisplay(content=f"**👑 Permissão de Administrador:** {'Sim' if self.role.permissions.administrator else 'Não'}"),
            discord.ui.ActionRow(
                discord.ui.Button(label="Editar Nome/Cor", style=discord.ButtonStyle.blurple, emoji="✍️", id=1),
                discord.ui.Button(label="Alternar Separador", style=discord.ButtonStyle.gray, emoji="📌", id=2),
                discord.ui.Button(label="Alternar Mencionável", style=discord.ButtonStyle.gray, emoji="🔔", id=3)
            ),
            accent_colour=self.role.color or discord.Colour.dark_theme()
        )
        self.add_item(container)

        # Conectando os botões
        btn_nome_cor = self.find_item(1)
        btn_separar = self.find_item(2)
        btn_mencionar = self.find_item(3)

        if btn_nome_cor: btn_nome_cor.callback = self.editar_nome_cor
        if btn_separar: btn_separar.callback = self.alternar_separador
        if btn_mencionar: btn_mencionar.callback = self.alternar_mencionavel

    async def editar_nome_cor(self, interaction: discord.Interaction):
        class ModalEdicao(discord.ui.Modal, title="Editar Nome e Cor"):
            nome = discord.ui.TextInput(label="Novo Nome", default=self.role.name, max_length=100)
            cor = discord.ui.TextInput(label="Nova Cor (Hexadecimal)", placeholder="#FF0000", default=str(self.role.color), required=False, max_length=7)

            def __init__(self, role_ref: discord.Role):
                super().__init__()
                self.role_ref = role_ref

            async def on_submit(self, interaction_modal: discord.Interaction):
                cor_limpa = self.cor.value.strip()
                if cor_limpa and not cor_limpa.startswith("#"):
                    cor_limpa = f"#{cor_limpa}"
                
                try:
                    nova_cor = discord.Colour.from_str(cor_limpa) if cor_limpa else discord.Colour.default()
                    await self.role_ref.edit(name=self.nome.value.strip(), color=nova_cor)
                    await interaction_modal.response.send_message(f"✅ O cargo **{self.nome.value}** foi atualizado! Rode o comando novamente para ver as mudanças.", ephemeral=True)
                except ValueError:
                    await interaction_modal.response.send_message("❌ Cor inválida! Use o formato hexadecimal (ex: #FF0000).", ephemeral=True)
                
        await interaction.response.send_modal(ModalEdicao(self.role))

    async def alternar_separador(self, interaction: discord.Interaction):
        novo_estado = not self.role.hoist
        await self.role.edit(hoist=novo_estado)
        await interaction.response.send_message(f"✅ Status de separação alterado para: **{'Sim' if novo_estado else 'Não'}**.", ephemeral=True)

    async def alternar_mencionavel(self, interaction: discord.Interaction):
        novo_estado = not self.role.mentionable
        await self.role.edit(mentionable=novo_estado)
        await interaction.response.send_message(f"✅ Status de mencionável alterado para: **{'Sim' if novo_estado else 'Não'}**.", ephemeral=True)


class MenuApagarCargo(discord.ui.LayoutView):
    def __init__(self, role: discord.Role):
        super().__init__(timeout=60)
        self.role = role

        container = discord.ui.Container(
            discord.ui.Section(
                discord.ui.TextDisplay(content=f"## ⚠️ AVISO DE EXCLUSÃO"),
                discord.ui.TextDisplay(content=f"Você está prestes a **APAGAR DEFINITIVAMENTE** o cargo {self.role.mention}.\nEsta ação não pode ser desfeita.")
            ),
            discord.ui.ActionRow(
                discord.ui.Button(label="Confirmar Exclusão", style=discord.ButtonStyle.red, emoji="🗑️", id=1)
            ),
            accent_colour=discord.Colour.red()
        )
        self.add_item(container)
        
        btn_apagar = self.find_item(1)
        if btn_apagar:
            btn_apagar.callback = self.confirmar_exclusao

    async def confirmar_exclusao(self, interaction: discord.Interaction):
        nome_cargo = self.role.name
        await self.role.delete(reason=f"Apagado pelo admin {interaction.user.name}")
        
        # Como o layout principal já foi enviado, enviamos uma resposta rápida
        await interaction.response.send_message(f"✅ O cargo **{nome_cargo}** foi pulverizado com sucesso!", ephemeral=True)


# ====================================================================
# COMANDOS PRINCIPAIS
# ====================================================================
class RoleCommands(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # A mágica da validação de acesso: default_permissions faz com que o grupo só apareça 
    # para quem tem a permissão de "Gerenciar Cargos" (Admins, Managers, Mods e Owners).
    role_group = app_commands.Group(
        name="cargo", 
        description="Gerencie os cargos com facilidade!",
        default_permissions=discord.Permissions(manage_roles=True)
    )

    def _verificar_hierarquia(self, interaction: discord.Interaction, role: discord.Role) -> bool | str:
        """Verifica se o bot e o usuário têm permissão na hierarquia para tocar no cargo."""
        if role >= interaction.guild.me.top_role:
            return "Meu cargo está abaixo desse. Peça ao dono para subir o cargo do Nino nas configurações!"
        if interaction.user.id != interaction.guild.owner_id and role >= interaction.user.top_role:
            return "Você não pode modificar um cargo igual ou superior ao seu próprio!"
        return True


    @role_group.command(name="criar", description="Cria um novo cargo no servidor.")
    @app_commands.describe(nome="Nome do cargo", cor="Cor em Hexadecimal (ex: #FF0000)", separar="Separar dos outros membros online?", mencionar="Qualquer um pode mencionar?")
    @app_commands.checks.has_permissions(manage_roles=True)
    @app_commands.checks.bot_has_permissions(manage_roles=True)
    async def criar_cargo(self, interaction: discord.Interaction, nome: str, cor: str = None, separar: bool = False, mencionar: bool = False):
        await interaction.response.defer(ephemeral=True)
        
        try:
            cor_final = discord.Colour.from_str(cor) if cor else discord.Colour.default()
            novo_cargo = await interaction.guild.create_role(
                name=nome, colour=cor_final, hoist=separar, mentionable=mencionar, reason=f"Criado por {interaction.user.name}"
            )
            await interaction.followup.send(f"✅ O cargo {novo_cargo.mention} foi criado com sucesso!")
        except ValueError:
            await interaction.followup.send("❌ Cor inválida! Use o formato Hexadecimal (ex: #FF0000).")


    @role_group.command(name="apagar", description="Apaga um cargo do servidor.")
    @app_commands.describe(cargo="O cargo que deseja destruir.")
    @app_commands.checks.has_permissions(manage_roles=True)
    @app_commands.checks.bot_has_permissions(manage_roles=True)
    async def apagar_cargo(self, interaction: discord.Interaction, cargo: discord.Role):
        await interaction.response.defer(ephemeral=True)

        hierarquia_ok = self._verificar_hierarquia(interaction, cargo)
        if hierarquia_ok is not True:
            return await interaction.followup.send(f"❌ {hierarquia_ok}")

        view_apagar = MenuApagarCargo(role=cargo)
        await interaction.followup.send(view=view_apagar)


    @role_group.command(name="editar", description="Abre o painel de edição de um cargo.")
    @app_commands.describe(cargo="O cargo que deseja editar.")
    @app_commands.checks.has_permissions(manage_roles=True)
    @app_commands.checks.bot_has_permissions(manage_roles=True)
    async def editar_cargo(self, interaction: discord.Interaction, cargo: discord.Role):
        await interaction.response.defer(ephemeral=True)

        hierarquia_ok = self._verificar_hierarquia(interaction, cargo)
        if hierarquia_ok is not True:
            return await interaction.followup.send(f"❌ {hierarquia_ok}")

        view_edicao = MenuEdicaoCargo(role=cargo)
        await interaction.followup.send(view=view_edicao)


    @role_group.command(name='adicionar_membros', description='📥 | Dê um ou mais cargos a um ou mais usuários')
    @app_commands.describe(users="Mencione os usuários (@User1 @User2)", roles="Mencione os cargos (@Cargo1 @Cargo2)")
    @app_commands.checks.has_permissions(manage_roles=True)
    @app_commands.checks.bot_has_permissions(manage_roles=True)
    async def user_give_roles(self, interaction: discord.Interaction, users: str, roles: str):
        await interaction.response.defer(ephemeral=True)

        # OTIMIZAÇÃO E SEGURANÇA: Regex extrai apenas os números (IDs puros), ignorando espaços quebrados!
        users_ids = [int(id) for id in re.findall(r'<@!?(\d+)>', users)]
        roles_ids = [int(id) for id in re.findall(r'<@&(\d+)>', roles)]

        if not users_ids or not roles_ids:
            return await interaction.followup.send("❌ Formato inválido! Você deve **Mencionar** os usuários e os cargos corretamente.")

        # Converte os IDs em objetos reais do Discord
        lista_cargos = [interaction.guild.get_role(r_id) for r_id in roles_ids if interaction.guild.get_role(r_id)]
        lista_membros = [interaction.guild.get_member(u_id) for u_id in users_ids if interaction.guild.get_member(u_id)]

        # Trava de Segurança
        for cargo in lista_cargos:
            hierarquia_ok = self._verificar_hierarquia(interaction, cargo)
            if hierarquia_ok is not True:
                return await interaction.followup.send(f"❌ Parando operação! Problema com o cargo {cargo.name}: {hierarquia_ok}")

        # Aplica a todos os usuários
        for membro in lista_membros:
            cargos_para_adicionar = [c for c in lista_cargos if c not in membro.roles]
            if cargos_para_adicionar:
                await membro.add_roles(*cargos_para_adicionar, reason=f"Comando executado por {interaction.user.name}")

        text_membros = " - ".join([m.mention for m in lista_membros])
        text_cargos = " - ".join([c.mention for c in lista_cargos])

        embed = discord.Embed(
            title="Cargos adicionados com sucesso!",
            description=f"### 👥 Usuários afetados:\n{text_membros}\n### 🏷️ Cargos adicionados:\n{text_cargos}",
            color=discord.Colour.brand_green()
        )
        interaction.extras["to_log_embed"] = embed
        await interaction.followup.send(embed=embed)


    @role_group.command(name='remover_membros', description='📤 | Remova um ou mais cargos de um ou mais usuários')
    @app_commands.describe(users="Mencione os usuários (@User1 @User2)", roles="Mencione os cargos (@Cargo1 @Cargo2)")
    @app_commands.checks.has_permissions(manage_roles=True)
    @app_commands.checks.bot_has_permissions(manage_roles=True)
    async def user_remove_roles(self, interaction: discord.Interaction, users: str, roles: str):
        await interaction.response.defer(ephemeral=True)

        users_ids = [int(id) for id in re.findall(r'<@!?(\d+)>', users)]
        roles_ids = [int(id) for id in re.findall(r'<@&(\d+)>', roles)]

        if not users_ids or not roles_ids:
            return await interaction.followup.send("❌ Formato inválido! Você deve **Mencionar** os usuários e os cargos.")

        lista_cargos = [interaction.guild.get_role(r_id) for r_id in roles_ids if interaction.guild.get_role(r_id)]
        lista_membros = [interaction.guild.get_member(u_id) for u_id in users_ids if interaction.guild.get_member(u_id)]

        for cargo in lista_cargos:
            hierarquia_ok = self._verificar_hierarquia(interaction, cargo)
            if hierarquia_ok is not True:
                return await interaction.followup.send(f"❌ Parando operação! Problema com o cargo {cargo.name}: {hierarquia_ok}")

        for membro in lista_membros:
            cargos_para_remover = [c for c in lista_cargos if c in membro.roles]
            if cargos_para_remover:
                await membro.remove_roles(*cargos_para_remover, reason=f"Comando executado por {interaction.user.name}")

        text_membros = " - ".join([m.mention for m in lista_membros])
        text_cargos = " - ".join([c.mention for c in lista_cargos])

        embed = discord.Embed(
            title="Cargos removidos com sucesso!",
            description=f"### 👥 Usuários afetados:\n{text_membros}\n### 🗑️ Cargos removidos:\n{text_cargos}",
            color=discord.Colour.brand_green()
        )
        interaction.extras["to_log_embed"] = embed
        await interaction.followup.send(embed=embed)


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Comandos de administração de CARGOS carregados com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(RoleCommands(bot))