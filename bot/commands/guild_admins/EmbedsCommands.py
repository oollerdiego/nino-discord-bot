import re

import discord
from discord import app_commands
from discord.ext import commands


# ====================================================================
# ESTRUTURA DE DADOS DO RASCUNHO (O "Cérebro" do Construtor)
# ====================================================================
class DadosContainer:
    def __init__(self):
        self.titulo = "Novo Container"
        self.descricao = "Descrição do container..."
        self.cor = "#5865F2"
        self.thumbnail_url = None
        self.media_url = None
        self.usar_separador = True
        self.botoes_link = []
        self.spoiler = False

    def gerar_componentes(self) -> discord.ui.Container:
        """Transforma os dados puros num Container Oficial do Discord V2"""
        itens_container = []
        itens_texto = []
        
        texto_titulo = f"||{self.titulo}||" if self.spoiler and self.titulo else self.titulo
        texto_desc = f"||{self.descricao}||" if self.spoiler and self.descricao else self.descricao

        if texto_titulo:
            itens_texto.append(discord.ui.TextDisplay(content=f"## {texto_titulo}"))
        if texto_desc:
            itens_texto.append(discord.ui.TextDisplay(content=texto_desc))

        # BYPASS DO BUG DA BIBLIOTECA (Se não tem thumbnail, não usa Section)
        if self.thumbnail_url:
            acessorio = discord.ui.Thumbnail(media=self.thumbnail_url)
            secao = discord.ui.Section(*itens_texto, accessory=acessorio)
            itens_container.append(secao)
        else:
            itens_container.extend(itens_texto)

        # Separador
        if self.usar_separador and itens_texto:
            itens_container.append(discord.ui.Separator(spacing=discord.SeparatorSpacing.small))

        # Galeria de Mídia
        if self.media_url:
            itens_container.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=self.media_url)))

        # Botões de Link
        if self.botoes_link:
            linha_botoes = discord.ui.ActionRow()
            for btn in self.botoes_link:
                linha_botoes.add_item(discord.ui.Button(label=btn["label"], url=btn["url"], style=discord.ButtonStyle.link))
            itens_container.append(linha_botoes)

        # Processamento de Cor Segura
        try:
            cor_final = discord.Colour.from_str(self.cor) if self.cor else discord.Colour.default()
        except ValueError:
            cor_final = discord.Colour.default()

        return discord.ui.Container(*itens_container, accent_colour=cor_final)


# ====================================================================
# INTERFACE DO CONSTRUTOR (WYSIWYG)
# ====================================================================
class ConstrutorLayoutUI(discord.ui.LayoutView):
    def __init__(self, autor: discord.Member, arquivo_inicial: discord.Attachment = None, mensagem_alvo: discord.Message = None):
        super().__init__(timeout=900) 
        self.autor = autor
        self.mensagem_alvo = mensagem_alvo 
        
        self.containers = [DadosContainer()]
        self.foco_atual = 0 

        if arquivo_inicial:
            self.containers[0].media_url = arquivo_inicial.url

        self.atualizar_interface()

    def gerar_layout_final(self) -> discord.ui.LayoutView:
        """Gera a versão limpa, pronta para ser enviada"""
        visao_final = discord.ui.LayoutView()
        for dados in self.containers:
            visao_final.add_item(dados.gerar_componentes())
        return visao_final

    def atualizar_interface(self):
        self.clear_items()

        # O NOVO CABEÇALHO NATIVO (Resolve o Bug do "content")
        titulo_estudio = "### 🛠️ Estúdio de Edição (O conteúdo antigo será substituído)" if self.mensagem_alvo else "### 🛠️ Estúdio de Criação de Layouts V2"
        self.add_item(discord.ui.TextDisplay(content=titulo_estudio))

        # Adiciona o Preview
        for dados in self.containers:
            self.add_item(dados.gerar_componentes())

        # Adiciona os Controlos do Construtor
        linha_nav = discord.ui.ActionRow(
            discord.ui.Button(label="◀", style=discord.ButtonStyle.gray, custom_id="nav_esq", disabled=(self.foco_atual == 0)),
            discord.ui.Button(label=f"Editando Container {self.foco_atual + 1}/{len(self.containers)}", style=discord.ButtonStyle.blurple, custom_id="nav_indicador", disabled=True),
            discord.ui.Button(label="▶", style=discord.ButtonStyle.gray, custom_id="nav_dir", disabled=(self.foco_atual == len(self.containers) - 1)),
            discord.ui.Button(label="➕ Adicionar", style=discord.ButtonStyle.green, custom_id="nav_add"),
            discord.ui.Button(label="🗑️ Remover", style=discord.ButtonStyle.red, custom_id="nav_rem", disabled=(len(self.containers) <= 1))
        )

        container_focado = self.containers[self.foco_atual]
        texto_separador = "🔀 Ocultar Separador" if container_focado.usar_separador else "🔀 Mostrar Separador"
        texto_spoiler = "👁️ Remover Spoiler" if container_focado.spoiler else "🫣 Marcar Spoiler"
        
        linha_edit = discord.ui.ActionRow(
            discord.ui.Button(label="✏️ Textos e Cor", style=discord.ButtonStyle.gray, custom_id="edit_textos"),
            discord.ui.Button(label="🖼️ Mídias", style=discord.ButtonStyle.gray, custom_id="edit_midias"),
            discord.ui.Button(label="🔘 Botão de Link", style=discord.ButtonStyle.gray, custom_id="edit_botao", disabled=(len(container_focado.botoes_link) >= 5)),
            discord.ui.Button(label=texto_separador, style=discord.ButtonStyle.gray, custom_id="edit_separador"),
            discord.ui.Button(label=texto_spoiler, style=discord.ButtonStyle.gray, custom_id="edit_spoiler")
        )

        linha_final = discord.ui.ActionRow(
            discord.ui.Button(label="✅ Substituir Mensagem" if self.mensagem_alvo else "✅ Enviar (App)", style=discord.ButtonStyle.green, custom_id="final_app"),
            discord.ui.Button(label="🔗 Enviar (Webhook)", style=discord.ButtonStyle.blurple, custom_id="final_web")
        )

        # FIM DO MONKEY PATCHING: Conectar o callback de forma segura
        for linha in [linha_nav, linha_edit, linha_final]:
            for componente in linha.children:
                if getattr(componente, "custom_id", None) and componente.custom_id != "nav_indicador":
                    componente.callback = self.process_interaction

        self.add_item(linha_nav)
        self.add_item(linha_edit)
        self.add_item(linha_final)

    # Gestão de Permissões Básica
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user != self.autor:
            await interaction.response.send_message("❌ Não podes usar o construtor de outra pessoa.", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        self.clear_items()
        self.add_item(discord.ui.TextDisplay(content="### ⏳ Tempo de construção esgotado."))

    async def on_action_button_click(self, interaction: discord.Interaction, button_id: str):
        focado = self.containers[self.foco_atual]

        if button_id == "nav_esq": self.foco_atual -= 1
        elif button_id == "nav_dir": self.foco_atual += 1
        elif button_id == "nav_add":
            self.containers.append(DadosContainer())
            self.foco_atual = len(self.containers) - 1
        elif button_id == "nav_rem":
            self.containers.pop(self.foco_atual)
            self.foco_atual = max(0, self.foco_atual - 1)
        elif button_id == "edit_separador":
            focado.usar_separador = not focado.usar_separador
        elif button_id == "edit_spoiler":
            focado.spoiler = not focado.spoiler
        
        self.atualizar_interface()
        await interaction.response.edit_message(view=self)

    async def process_interaction(self, interaction: discord.Interaction):
        custom_id = interaction.data.get("custom_id")
        focado = self.containers[self.foco_atual]

        if custom_id in ["nav_esq", "nav_dir", "nav_add", "nav_rem", "edit_separador", "edit_spoiler"]:
            await self.on_action_button_click(interaction, custom_id)
            return

        if custom_id == "edit_textos":
            class ModalTextos(discord.ui.Modal, title="Editar Textos"):
                tit = discord.ui.TextInput(label="Título (Opcional)", default=focado.titulo, required=False)
                desc = discord.ui.TextInput(label="Descrição (Opcional)", style=discord.TextStyle.paragraph, default=focado.descricao, required=False)
                cor = discord.ui.TextInput(label="Cor Hex", default=focado.cor, required=False, max_length=7)
                async def on_submit(self, i: discord.Interaction):
                    focado.titulo = self.tit.value
                    focado.descricao = self.desc.value
                    focado.cor = self.cor.value if self.cor.value.startswith("#") or not self.cor.value else f"#{self.cor.value}"
                    view_pai.atualizar_interface()
                    await i.response.edit_message(view=view_pai)
            view_pai = self
            await interaction.response.send_modal(ModalTextos())

        elif custom_id == "edit_midias":
            class ModalMidias(discord.ui.Modal, title="Editar Mídias (Links)"):
                thumb = discord.ui.TextInput(label="URL da Thumbnail (Opcional)", default=focado.thumbnail_url, required=False)
                img = discord.ui.TextInput(label="URL da Galeria (Opcional)", default=focado.media_url, required=False)
                
                async def on_submit(self, i: discord.Interaction):
                    # VALIDAÇÃO DA THUMBNAIL
                    if self.thumb.value and not self.thumb.value.startswith(("http://", "https://")):
                        return await i.response.send_message("❌ O link da Thumbnail é inválido! Tem de começar com `http://` ou `https://`.", ephemeral=True)
                    
                    # VALIDAÇÃO DA GALERIA
                    if self.img.value and not self.img.value.startswith(("http://", "https://")):
                        return await i.response.send_message("❌ O link da Galeria é inválido! Tem de começar com `http://` ou `https://`.", ephemeral=True)

                    # Se passar nas validações, guarda e atualiza!
                    focado.thumbnail_url = self.thumb.value
                    focado.media_url = self.img.value
                    view_pai.atualizar_interface()
                    await i.response.edit_message(view=view_pai)
            
            view_pai = self
            await interaction.response.send_modal(ModalMidias())

        elif custom_id == "edit_botao":
            class ModalBotao(discord.ui.Modal, title="Adicionar Botão de Link"):
                label = discord.ui.TextInput(label="Nome do Botão", max_length=80)
                url = discord.ui.TextInput(label="Link (https://...)")
                async def on_submit(self, i: discord.Interaction):
                    if not self.url.value.startswith(("http://", "https://")):
                        return await i.response.send_message("❌ O link deve começar com http:// ou https://", ephemeral=True)
                    focado.botoes_link.append({"label": self.label.value, "url": self.url.value})
                    view_pai.atualizar_interface()
                    await i.response.edit_message(view=view_pai)
            view_pai = self
            await interaction.response.send_modal(ModalBotao())

        elif custom_id == "final_app":
            layout_pronto = self.gerar_layout_final()
            
            if self.mensagem_alvo:
                await self.mensagem_alvo.edit(content=None, view=layout_pronto)
                await interaction.response.send_message("✅ Mensagem atualizada com sucesso!", ephemeral=True)
            else:
                await interaction.channel.send(view=layout_pronto)
                await interaction.response.send_message("✅ Layout enviado com sucesso!", ephemeral=True)
            
            self.stop()

        elif custom_id == "final_web":
            if not interaction.user.guild_permissions.manage_webhooks:
                return await interaction.response.send_message("❌ Precisas da permissão **Gerenciar Webhooks** para usar esta função.", ephemeral=True)

            class ModalWebhook(discord.ui.Modal, title="Envio via Webhook"):
                url_web = discord.ui.TextInput(label="Link do Webhook")
                async def on_submit(self, i: discord.Interaction):
                    await i.response.defer(ephemeral=True)
                    try:
                        webhook = discord.Webhook.from_url(self.url_web.value, client=i.client)
                        await webhook.send(view=view_pai.gerar_layout_final())
                        await i.followup.send("✅ Layout enviado via Webhook com sucesso!")
                        view_pai.stop()
                    except ValueError:
                        await i.followup.send("❌ URL de Webhook inválida.")
                    except discord.HTTPException as e:
                        await i.followup.send(f"❌ Erro de comunicação com o Webhook: {e}")
            
            view_pai = self
            await interaction.response.send_modal(ModalWebhook())


# ====================================================================
# COMANDOS PRINCIPAIS
# ====================================================================
class LayoutsCommands(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    layout_group = app_commands.Group(
        name='layout', 
        description='Crie e edite painéis V2 impressionantes.',
        default_permissions=discord.Permissions(manage_messages=True)
    )

    @layout_group.command(name='criar', description='🎨 | Abre o Estúdio de Criação de Layouts V2.')
    @app_commands.describe(arquivo_anexo="Opcional: Anexe uma imagem para começar.")
    @app_commands.checks.has_permissions(manage_messages=True, read_message_history=True)
    @app_commands.checks.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def create_layout(self, interaction: discord.Interaction, arquivo_anexo: discord.Attachment = None):
        if arquivo_anexo and not arquivo_anexo.content_type.startswith("image/"):
            return await interaction.response.send_message("❌ O arquivo precisa ser uma imagem!", ephemeral=True)

        construtor = ConstrutorLayoutUI(autor=interaction.user, arquivo_inicial=arquivo_anexo)
        # O envio agora é FEITO APENAS COM A VIEW, sem content!
        await interaction.response.send_message(view=construtor, ephemeral=True)


    @layout_group.command(name='editar', description='✏️ | Substitui o Layout de uma mensagem enviada pelo Nino.')
    @app_commands.describe(id_mensagem="O ID da mensagem que deseja editar (Deve estar neste canal).")
    @app_commands.checks.has_permissions(manage_messages=True, read_message_history=True)
    @app_commands.checks.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def edit_layout(self, interaction: discord.Interaction, id_mensagem: str):
        await interaction.response.defer(ephemeral=True)
        
        try:
            msg = await interaction.channel.fetch_message(int(id_mensagem))
        except (discord.NotFound, ValueError):
            return await interaction.followup.send("❌ Mensagem não encontrada neste canal ou ID inválido.")
            
        if msg.author != self.bot.user:
            return await interaction.followup.send("❌ Só posso editar mensagens que foram enviadas por mim (App).")

        construtor = ConstrutorLayoutUI(autor=interaction.user, mensagem_alvo=msg)
        # O envio agora é FEITO APENAS COM A VIEW, sem content!
        await interaction.followup.send(view=construtor, ephemeral=True)


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Módulo avançado de LAYOUTS carregado com sucesso!")


async def setup(bot: commands.Bot):
    await bot.add_cog(LayoutsCommands(bot))