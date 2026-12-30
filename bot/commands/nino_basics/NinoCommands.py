import aiohttp
import asyncio
import random

import discord
from discord import app_commands
from discord.ext import commands

from lib.functions import FuncsUtillities
# Reutilizando o nosso dicionário global de permissões (Princípio DRY!)
from lib.functions.FuncsErrorTreatments import TRADUCOES_PERMISSOES


# ====================================================================
# INTERFACE DE PAGINAÇÃO DOS COMANDOS
# ====================================================================
class CommandsPagination(discord.ui.View):
    def __init__(self, embeds: list[discord.Embed]):
        super().__init__(timeout=180)
        self.embeds = embeds
        self.pagina_atual = 0
        self.total_paginas = len(embeds)

        # Botões de navegação
        self.btn_voltar = discord.ui.Button(label="◀ Voltar", style=discord.ButtonStyle.blurple, disabled=True)
        self.btn_voltar.callback = self.voltar_callback
        
        self.btn_indicador = discord.ui.Button(label=f"1/{self.total_paginas}", style=discord.ButtonStyle.gray, disabled=True)
        
        self.btn_avancar = discord.ui.Button(label="Avançar ▶", style=discord.ButtonStyle.blurple, disabled=(self.total_paginas <= 1))
        self.btn_avancar.callback = self.avancar_callback

        self.add_item(self.btn_voltar)
        self.add_item(self.btn_indicador)
        self.add_item(self.btn_avancar)

    def atualizar_estado_botoes(self):
        self.btn_indicador.label = f"{self.pagina_atual + 1}/{self.total_paginas}"
        self.btn_voltar.disabled = (self.pagina_atual == 0)
        self.btn_avancar.disabled = (self.pagina_atual == self.total_paginas - 1)

    async def voltar_callback(self, interaction: discord.Interaction):
        self.pagina_atual -= 1
        self.atualizar_estado_botoes()
        await interaction.response.edit_message(embed=self.embeds[self.pagina_atual], view=self)

    async def avancar_callback(self, interaction: discord.Interaction):
        self.pagina_atual += 1
        self.atualizar_estado_botoes()
        await interaction.response.edit_message(embed=self.embeds[self.pagina_atual], view=self)


# ====================================================================
# MENU SUSPENSO DE AJUDA
# ====================================================================
class HelpMenuSelect(discord.ui.View):
    def __init__(self, bot: commands.Bot):
        super().__init__(timeout=180)
        self.bot = bot

    @discord.ui.select(
        placeholder='Com o que precisa de ajuda?',
        min_values=1, max_values=1,
        options=[
            discord.SelectOption(value='commands', emoji='<:infos_icon:0>', label='Comandos', description='Lista completa e paginada de comandos!'),
            discord.SelectOption(value='about_app', emoji='<:Joaca:0>', label='Sobre o Nino', description='Saiba tudo sobre o Nino!'),
            discord.SelectOption(value='about_ai', emoji='<:SparkleGeminiIcon:0>', label='Sobre a IA do Nino', description='Saiba como a nossa IA funciona!'),
            discord.SelectOption(value='privacy_and_terms', emoji='<:discord_certified_moderator:0>', label='Termos & Privacidade', description='Fique por dentro das nossas regras.'),
            discord.SelectOption(value='contact', emoji='<:Staff:0>', label='Entrar em contato', description='Precisa de ajuda direta?')
        ]
    )
    async def call_back(self, interaction: discord.Interaction, select: discord.ui.Select):
        
        # Paginação de Comandos
        if select.values[0] == 'commands':
            menus_user = "\n".join([c.name for c in self.bot.tree.get_commands(type=discord.AppCommandType.user)]) or "Nenhum"
            menus_msg = "\n".join([c.name for c in self.bot.tree.get_commands(type=discord.AppCommandType.message)]) or "Nenhum"

            embed_context = discord.Embed(
                title="⚙️ MENUS DE CONTEXTO",
                description=f"### - Apps de Usuário\n**{menus_user}**\n### - Apps de Mensagem\n**{menus_msg}**",
                color=discord.Colour.yellow()
            )
            
            lista_slash = [f"### /{cmd.qualified_name}\n{cmd.description}" for cmd in self.bot.tree.walk_commands() if isinstance(cmd, app_commands.Command)]
            chunks = [lista_slash[i:i + 6] for i in range(0, len(lista_slash), 6)]
            
            embeds_paginacao = [embed_context]
            for i, chunk in enumerate(chunks):
                em = discord.Embed(description="## LISTA DE COMANDOS\n" + "\n".join(chunk), color=discord.Colour.brand_red())
                embeds_paginacao.append(em)

            view_paginada = CommandsPagination(embeds=embeds_paginacao)
            return await interaction.response.send_message(embed=embeds_paginacao[0], view=view_paginada, ephemeral=True)

        # Sobre o Bot
        if select.values[0] == 'about_app':
            embed = discord.Embed(
                title=f'<:Joaca:0> Sobre o {self.bot.user.name}',
                description=f'O {self.bot.user.name} é o seu assistente interativo no Discord! Criado com foco em qualidade, diversão e eficiência, ele nasceu para trazer vida ao seu servidor.',
                color=discord.Colour.blurple()
            )
            embed.set_image(url='https://cdn.discordapp.com/attachments/0/0/148_Sem_Titulo_20250409101517.png')
            return await interaction.response.send_message(embed=embed, ephemeral=True)

        # Sobre a IA
        if select.values[0] == 'about_ai':
            embed = discord.Embed(
                title='<:SparkleGeminiIcon:0> Sobre a IA do Nino',
                description=(
                    f"A Inteligência Artificial do {self.bot.user.name} foi construída para trazer uma personalidade viva ao seu servidor.\n\n"
                    "**Como usar?**\n"
                    "- Membros Apoiadores (Boosters) possuem acesso ilimitado.\n"
                    "- Membros comuns utilizam **Penas de Energia** (que resetam à meia noite) para interagir.\n\n"
                    "Lembre-se de dar as permissões necessárias (Ler e Enviar mensagens) para que a IA funcione perfeitamente no seu servidor!"
                ),
                color=discord.Colour.blurple()
            )
            embed.set_image(url='https://media.discordapp.net/attachments/0/0/20241224_000410.gif')
            return await interaction.response.send_message(embed=embed, ephemeral=True)
        
        # Privacidade
        if select.values[0] == 'privacy_and_terms':
            embed = discord.Embed(
                description="> ⚠️ **Jamais exponha dados pessoais.**\n> ⚠️ **Nossa equipe nunca pedirá senhas!**\n\nLeia nossos Termos de Uso completos no Servidor de Suporte oficial.",
                color=discord.Colour.yellow()
            )
            return await interaction.response.send_message(content="**Servidor de Suporte:** https://discord.gg/SEU-CONVITE", embed=embed, ephemeral=True)
        
        # Contato
        if select.values[0] == 'contact':
            embed = discord.Embed(
                title='<:Joaca:0> Contatando o Suporte',
                description='Pode contar connosco através do Servidor de Suporte oficial ou utilize o comando `/nino feedback` para reportar falhas e enviar sugestões.',
                color=discord.Colour.blurple()
            )
            return await interaction.response.send_message(content="**Suporte:** https://discord.gg/SEU-CONVITE", embed=embed, ephemeral=True)


# ====================================================================
# COMANDOS PRINCIPAIS
# ====================================================================
class NinoCommands(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    nino_group = app_commands.Group(name="nino", description="Use algumas funções clássicas com o Nino")


    @nino_group.command(name="importar-emojis", description="📥 | Adicione emojis de outros servidores em seu servidor")
    @app_commands.describe(emojis="Cole aqui todos os emojis que você quer importar")
    @app_commands.default_permissions(create_expressions=True, manage_expressions=True)
    @app_commands.checks.bot_has_permissions(create_expressions=True, manage_expressions=True)
    @app_commands.checks.has_permissions(create_expressions=True, manage_expressions=True)
    async def import_emojis(self, interaction: discord.Interaction, emojis: str):
        # Avisa o Discord que o bot está pensando (evita dar erro de tempo)
        await interaction.response.defer(ephemeral=True)

        # Verifica se o bot tem permissão de gerenciar emojis
        if not interaction.guild.me.guild_permissions.manage_expressions:
            return await interaction.followup.send("Eu preciso da permissão de 'Gerenciar Expressões/Emojis' neste servidor para fazer isso!")

        # Pega a lista de emojis usando uma função de FunsUtillities
        lista_emojis = await FuncsUtillities.get_multiple_emojis(texto=emojis)

        if not lista_emojis:
            return await interaction.followup.send("Não achei nenhum emoji válido na sua mensagem. Você mandou emojis padrão?")

        # Pega os limites do servidor
        limite = interaction.guild.emoji_limit
        emojis_parados_atuais = len([e for e in interaction.guild.emojis if not e.animated])
        emojis_animados_atuais = len([e for e in interaction.guild.emojis if e.animated])

        adicionados = 0
        
        # Inicia o baixador de imagens da internet
        async with aiohttp.ClientSession() as session:
            for emj in lista_emojis:
                
                # Verifica se ainda tem espaço no servidor
                if emj['animated'] and emojis_animados_atuais >= limite:
                    continue 
                elif not emj['animated'] and emojis_parados_atuais >= limite:
                    continue

                # Baixa a imagem para a memória
                async with session.get(emj['url']) as response:
                    if response.status == 200:
                        imagem_na_memoria = await response.read()

                        # Tenta criar o emoji no servidor
                        try:
                            await interaction.guild.create_custom_emoji(name=emj['name'], image=imagem_na_memoria)
                            adicionados += 1
                            
                            # Atualiza a contagem de espaço
                            if emj['animated']:
                                emojis_animados_atuais += 1
                            else:
                                emojis_parados_atuais += 1
                                
                            # Espera 2 segundos para o Discord não bloquear o bot (Ratelimit)
                            await asyncio.sleep(2)
                            
                        except Exception as e:
                            print(f"Erro ao adicionar emoji: {e}")

        # 10. Manda a mensagem final
        await interaction.followup.send(f"Prontinho! Consegui adicionar `{adicionados}` emoji(s) no servidor.")


    @nino_group.command(name="info-emoji", description="😉 | Conheça mais sobre algum emoji")
    @app_commands.describe(emoji="Escolha o emoji para obter informações.")
    async def emoji_info(self, interaction: discord.Interaction, emoji: str):
        await interaction.response.defer()
        emoji_infos = await FuncsUtillities.get_info_emoji(emoji=emoji)

        if not emoji_infos:
            return await interaction.followup.send(f"Ops, não achei nenhum emoji válido em `{emoji}`")

        embed = discord.Embed(title="INFORMAÇÃO SOBRE O EMOJI", color=discord.Colour.random())
        embed.add_field(name="NOME:", value=emoji_infos['name'], inline=False)
        embed.add_field(name="ID:", value=emoji_infos['id'], inline=False)
        embed.add_field(name="MENÇÃO:", value=f"`{emoji_infos['mention']}`", inline=False)
        embed.set_image(url=emoji_infos['url'])

        await interaction.followup.send(embed=embed)


    @nino_group.command(name="info-cargo", description="👮 | Saiba as informações de um cargo")
    @app_commands.describe(role="Escolha o cargo para exibir as informações.")
    async def role_informations(self, interaction: discord.Interaction, role: discord.Role):
        await interaction.response.defer()

        # OTIMIZAÇÃO DRY: Traduz as permissões ativas usando o dicionário global!
        permissoes_ativas = []
        for perm_nome, valor in role.permissions:
            if valor: # Se for True
                nome_traduzido = TRADUCOES_PERMISSOES.get(perm_nome, perm_nome.replace('_', ' ').title())
                permissoes_ativas.append(f"`{nome_traduzido}`")
        
        texto_permissoes = ", ".join(permissoes_ativas) if permissoes_ativas else "`Nenhuma permissão especial`"

        embed = discord.Embed(
            title="INFORMAÇÕES DO CARGO",
            description=f"## {role.mention}\n\n**PERMISSÕES ATIVAS:**\n{texto_permissoes}",
            color=role.color or discord.Colour.random()
        )
        embed.add_field(name="NOME:", value=role.name, inline=False)
        embed.add_field(name="ID:", value=role.id, inline=False)
        embed.add_field(name="CRIAÇÃO:", value=f"<t:{int(role.created_at.timestamp())}:F>", inline=False)
        embed.add_field(name="POSIÇÃO:", value=f"`{role.position}`", inline=False)
        
        if role.display_icon:
            embed.set_thumbnail(url=role.display_icon.url)

        await interaction.followup.send(embed=embed)


    @nino_group.command(name="info-canal", description="📄 | Veja as informações de um canal")
    async def info_channel(self, interaction: discord.Interaction, channel: discord.abc.GuildChannel):
        await interaction.response.defer()
        
        embed = discord.Embed(
            title="INFORMAÇÕES DO CANAL",
            description=f"## {channel.mention}",
            color=discord.Colour.random()
        )
        embed.add_field(name="NOME:", value=channel.name.upper(), inline=False)
        embed.add_field(name="ID:", value=channel.id, inline=False)
        embed.add_field(name="CRIAÇÃO:", value=f"<t:{int(channel.created_at.timestamp())}:F>", inline=False)
        
        await interaction.followup.send(embed=embed)


    @nino_group.command(name="info-servidor", description="📝 | Consulta informações sobre o servidor.")
    async def server_info(self, interaction: discord.Interaction):
        await interaction.response.defer()

        guild = interaction.guild
        descricao = guild.description or "Servidor sem descrição."

        embed = discord.Embed(
            title=f"## {guild.name}",
            description=f"-# ID: {guild.id}\n### DESCRIÇÃO:\n> {descricao}",
            color=discord.Color.blurple()
        )
        embed.add_field(name="DONO:", value=guild.owner.mention, inline=False)
        embed.add_field(name="CRIAÇÃO:", value=f"<t:{int(guild.created_at.timestamp())}:F>", inline=False)
        embed.add_field(name="MEMBROS:", value=guild.member_count, inline=False)
        embed.add_field(name="CANAIS - Texto e Voz:", value=f"{len(guild.text_channels)} / {len(guild.voice_channels)}", inline=False)
        
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)
        if guild.banner:
            embed.set_image(url=guild.banner.url)

        await interaction.followup.send(embed=embed)


    @nino_group.command(name='ping', description='🚩 | Mostra a latência do BOT')
    async def ping(self, interaction: discord.Interaction):
        # Atraso zero para comandos ultra-rápidos
        await interaction.response.send_message(f'**pong!**\n`{round(self.bot.latency * 1000)}ms`', ephemeral=True)


    @nino_group.command(name='ajuda', description='🚨 | Precisa de ajuda com algo?')
    async def dropdown_for_support(self, interaction: discord.Interaction):
        embed = discord.Embed(
            description=f'### Olá, {interaction.user.mention}!\nSelecione uma das opções no menu abaixo para saber como o Nino funciona!',
            color=discord.Colour.orange()
        )
        await interaction.response.send_message(embed=embed, view=HelpMenuSelect(bot=self.bot), ephemeral=True)

    
    @nino_group.command(name='feedback', description='🚨 | Envie um feedback ou denúncia')
    async def do_feedback(self, interaction: discord.Interaction, comment: str, image: discord.Attachment = None):
        await interaction.response.defer(ephemeral=True)

        support_server = self.bot.get_guild(0)
        if not support_server:
            return await interaction.followup.send("Erro: Servidor de suporte indisponível.")
            
        feedback_channel = support_server.get_channel(0)

        embed_user = discord.Embed(
            title='USUÁRIO',
            description=f'### {interaction.user.mention}\n-# ID: {interaction.user.id}',
            color=discord.Colour.brand_red(),
        )
        
        embed_comment = discord.Embed(title='COMENTÁRIO', description=comment, color=discord.Colour.brand_red())

        embeds = [embed_user, embed_comment]
        if image:
            embed_img = discord.Embed(title='IMAGEM', color=discord.Colour.brand_red())
            embed_img.set_image(url=image.url) # Segurança da URL
            embeds.append(embed_img)

        await feedback_channel.send('## *NOVO FEEDBACK*', embeds=embeds)
        await interaction.followup.send('## *FEEDBACK ENVIADO*', embeds=embeds)


    @nino_group.command(name='emblemas', description='🏅 | Conheça os emblemas!')
    async def show_emblems(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        current_badges = [
            "<:Staff:0>", "<:A_Origem:0>", 
            "<:Booster:0>", "<:NinoHome:0>", 
            "<:Parceiro_Verificado:0>", "<:Tradutor:0>", 
            "<:Usuario_Banido:0>", "<:Testador_Experiente:0>", 
            "<:Um_App:0>", "<:Nino:0>", "<:Doador:0>"
        ]

        embed = discord.Embed(
            description=f"### EMBLEMAS EXISTENTES:\n{' '.join(current_badges)}",
            color=discord.Colour.random()
        )
        await interaction.followup.send(embed=embed)


    @nino_group.command(name='novidades', description='🕵️ | Últimas mudanças no App!')
    async def updates(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        try:
            support_server = await self.bot.fetch_guild(0)
            news_channel = await support_server.fetch_channel(0)
            
            updates_embeds = []
            async for news in news_channel.history(limit=10):
                if '<@&0>' in news.content:
                    desc = news.content.replace('<@&0>', '')   
                    em = discord.Embed(
                        description=f"-# <:update:0> - <t:{int(news.created_at.timestamp())}:R>\n{desc[:1997]}...",
                        color=discord.Color.brand_green()
                    )
                    updates_embeds.append(em)
                    if len(updates_embeds) == 3: break
            
            updates_embeds.reverse()
            if not updates_embeds:
                return await interaction.followup.send("Nenhuma novidade recente encontrada.")
                
            await interaction.followup.send('## Updates', embeds=updates_embeds)
            
        except Exception as e:
            print(f"Erro em novidades: {e}")
            await interaction.followup.send("Não consegui buscar as novidades agora. Tente mais tarde!")


    @nino_group.command(name="convidar", description="🦉 | Receba um convite do BOT")
    async def invite(self, interaction: discord.Interaction):
        await interaction.response.send_message("### Links Úteis:\n**App:** https://discord.com/oauth2/authorize?client_id=0\n**Suporte:** https://discord.gg/SEU-CONVITE", ephemeral=True)
            

    @nino_group.command(name='escolha', description="🦉 | Deixe-me escolher por você!")
    @app_commands.describe(terms="Separe os itens por vírgula ','")
    async def roulette(self, interaction: discord.Interaction, terms: str):
        cwords = [palavra.strip() for palavra in terms.split(',') if palavra.strip()]

        if len(cwords) < 2 or len(cwords) > 20:
            return await interaction.response.send_message(embed=discord.Embed(title="ERRO DE QUANTIDADE", description="A lista deve ter entre 2 a 20 itens.", color=discord.Colour.brand_red()))

        embed = discord.Embed(
            title="EU ESCOLHO!",
            description=f"Entre as opções...\nEu escolho...\n### - {random.choice(cwords)}",
            color=discord.Colour.blue()
        )
        await interaction.response.send_message(embed=embed)


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Comandos clássicos do Nino carregados com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(NinoCommands(bot))