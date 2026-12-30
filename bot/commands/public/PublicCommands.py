import re
import urllib.parse

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands


# ====================================================================
# INTERFACE DE PAGINAÇÃO (Híbrida e Transparente)
# ====================================================================
class YoutubePagination(discord.ui.View):
    def __init__(self, query: str, videos_ids: list, autor_id: int):
        super().__init__(timeout=180) 
        
        self.query = query
        self.autor_id = autor_id
        
        # Filtro Anti-Repetição
        ids_unicos = list(dict.fromkeys(videos_ids))
        self.video_ids = ids_unicos[:15] 
        self.pagina_atual = 0
        self.total_paginas = len(self.video_ids)

        # Criação do Menu Dropdown
        opcoes_do_menu = [
            discord.SelectOption(
                label=f"Ir para o Vídeo {i + 1}", 
                value=str(i),
                description=f"Salta diretamente para o resultado {i + 1}.",
                default=(i == 0)
            ) for i in range(self.total_paginas)
        ]
        
        self.menu_dropdown = discord.ui.Select(
            placeholder="✨ Escolha um vídeo específico da lista...", 
            options=opcoes_do_menu,
            row=0 
        )
        self.menu_dropdown.callback = self.menu_callback
        self.add_item(self.menu_dropdown)

        # Criação dos Botões
        self.btn_inicio = discord.ui.Button(label="⏮ Início", style=discord.ButtonStyle.secondary, row=1, disabled=True)
        self.btn_inicio.callback = self.inicio_callback
        self.add_item(self.btn_inicio)

        self.btn_voltar = discord.ui.Button(label="◀ Voltar", style=discord.ButtonStyle.blurple, row=1, disabled=True)
        self.btn_voltar.callback = self.voltar_callback
        self.add_item(self.btn_voltar)
        
        self.btn_indicador = discord.ui.Button(label=f"1/{self.total_paginas}", style=discord.ButtonStyle.gray, row=1, disabled=True)
        self.add_item(self.btn_indicador)
        
        self.btn_avancar = discord.ui.Button(label="Avançar ▶", style=discord.ButtonStyle.blurple, row=1, disabled=(self.total_paginas <= 1))
        self.btn_avancar.callback = self.avancar_callback
        self.add_item(self.btn_avancar)

        self.btn_fim = discord.ui.Button(label="Fim ⏭", style=discord.ButtonStyle.secondary, row=1, disabled=(self.total_paginas <= 1))
        self.btn_fim.callback = self.fim_callback
        self.add_item(self.btn_fim)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message("❌ Apenas quem fez a pesquisa pode usar este menu.", ephemeral=True)
            return False
        return True

    def obter_conteudo(self) -> str:
        """Gera o texto cru para o Discord criar o Player nativo, com FEEDBACK VISUAL"""
        video_id = self.video_ids[self.pagina_atual]
        link = f"https://www.youtube.com/watch?v={video_id}"
        
        # AQUI ESTÁ O FEEDBACK VISUAL! Adiciona um aviso discreto sobre a quantidade de vídeos.
        texto_quantidade = f"-# 📺 Foram encontrados {self.total_paginas} vídeos (Limite de 15).\n"
        
        return f"## 🔎 Resultados para: `{self.query}`\n{texto_quantidade}{link}"

    def atualizar_estado_botoes(self):
        self.btn_indicador.label = f"{self.pagina_atual + 1}/{self.total_paginas}"
        self.btn_inicio.disabled = (self.pagina_atual == 0)
        self.btn_voltar.disabled = (self.pagina_atual == 0)
        self.btn_avancar.disabled = (self.pagina_atual == self.total_paginas - 1)
        self.btn_fim.disabled = (self.pagina_atual == self.total_paginas - 1)

        for idx, opcao in enumerate(self.menu_dropdown.options):
            opcao.default = (idx == self.pagina_atual)

    # CALLBACKS
    async def processar_mudanca(self, interaction: discord.Interaction):
        self.atualizar_estado_botoes()
        await interaction.response.edit_message(content=self.obter_conteudo(), view=self)

    async def inicio_callback(self, interaction: discord.Interaction):
        self.pagina_atual = 0
        await self.processar_mudanca(interaction)

    async def voltar_callback(self, interaction: discord.Interaction):
        self.pagina_atual -= 1
        await self.processar_mudanca(interaction)

    async def avancar_callback(self, interaction: discord.Interaction):
        self.pagina_atual += 1
        await self.processar_mudanca(interaction)

    async def fim_callback(self, interaction: discord.Interaction):
        self.pagina_atual = self.total_paginas - 1
        await self.processar_mudanca(interaction)

    async def menu_callback(self, interaction: discord.Interaction):
        self.pagina_atual = int(self.menu_dropdown.values[0])
        await self.processar_mudanca(interaction)


# ====================================================================
# COMANDOS PÚBLICOS
# ====================================================================
class YoutubeSearch(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    ytbgrop = app_commands.Group(name="youtube", description="Aprecie o youtube no chat do Discord!")

    @ytbgrop.command(name='video', description='▶️ | Procure por um vídeo a partir do título diretamente pelo chat!')
    @app_commands.describe(
        video_name="Nome do vídeo que deseja procurar.",
        canal="Opcional: Filtro RIGOROSO por um canal específico.",
        remover_shorts="Deseja ocultar vídeos curtos (Shorts) da pesquisa?",
        busca_exata="Deseja buscar APENAS resultados idênticos ao que digitou?"
    )
    @app_commands.choices(remover_shorts=[
        app_commands.Choice(name="Sim (Apenas vídeos normais)", value=1),
        app_commands.Choice(name="Não (Mostrar tudo)", value=0)
    ])
    @app_commands.choices(busca_exata=[
        app_commands.Choice(name="Sim (Filtro máximo)", value=1),
        app_commands.Choice(name="Não (Busca geral e flexível)", value=0)
    ])
    async def video_search(
        self, 
        interaction: discord.Interaction, 
        video_name: str, 
        canal: str = None, 
        remover_shorts: app_commands.Choice[int] = None,
        busca_exata: app_commands.Choice[int] = None
    ):
        await interaction.response.defer()

        # A MÁGICA DA BUSCA EXATA
        # Se ele escolheu busca exata, colocamos as aspas no título. Se não, fica normal.
        if busca_exata and busca_exata.value == 1:
            query_busca = f'"{video_name}"'
        else:
            query_busca = video_name
        
        # Ajudamos o motor do YouTube injetando o canal na busca para trazer os mais relevantes primeiro
        if canal:
            query_busca += f" {canal}"
            
        if remover_shorts and remover_shorts.value == 1:
            query_busca += " -shorts"

        name_to_search = urllib.parse.quote_plus(query_busca)
        search_link = f"https://www.youtube.com/results?search_query={name_to_search}"

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(search_link) as response:
                    if response.status == 200:
                        html_content = await response.text()
                        
                        if remover_shorts and remover_shorts.value == 1:
                            padrao = r'"videoRenderer":\{"videoId":"([a-zA-Z0-9_-]{11})".*?"ownerText":\{"runs":\[\{"text":"([^"]+)"'
                        else:
                            padrao = r'"(?:videoRenderer|reelItemRenderer)":\{"videoId":"([a-zA-Z0-9_-]{11})".*?"ownerText":\{"runs":\[\{"text":"([^"]+)"'
                        
                        resultados_brutos = re.findall(padrao, html_content)
                        
                        videos_ids = []
                        
                        for video_id, nome_do_canal in resultados_brutos:
                            # Se o utilizador preencheu a opção "canal", ativamos a verificação
                            if canal:
                                if canal.lower() not in nome_do_canal.lower():
                                    continue 
                            
                            videos_ids.append(video_id)
                        
                        if not videos_ids:
                            mensagem_erro = f"Poxa, não encontrei vídeos de **{canal}** para a pesquisa: **{video_name}**." if canal else f"Poxa, não encontrei vídeos para a pesquisa: **{video_name}**."
                            return await interaction.followup.send(mensagem_erro)
                        
                        # Limpa o texto da query para ficar bonito na tela (Tira aspas duplas e o -shorts)
                        query_limpa = query_busca.replace(" -shorts", "").replace('"', '')

                        # Injeção da Paginação Híbrida
                        view_paginacao = YoutubePagination(
                            query=query_limpa, 
                            videos_ids=videos_ids, 
                            autor_id=interaction.user.id
                        )
                        
                        await interaction.followup.send(content=view_paginacao.obter_conteudo(), view=view_paginacao)
                        
                    else:
                        await interaction.followup.send("Opa, o YouTube não respondeu corretamente no momento. Tente novamente mais tarde!")
                        
        except Exception as e:
            print(f"Erro na pesquisa do YouTube: {e}")
            await interaction.followup.send("Ocorreu um erro interno ao tentar pesquisar o vídeo. Avise o suporte!")


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Comandos de YOUTUBE carregados com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(YoutubeSearch(bot))