import os
import inspect
from datetime import datetime

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv
from ollama import AsyncClient
from bs4 import BeautifulSoup

from lib.functions import FuncsUtillities
from commands.ai_processes.AiManager import AiManager, AIResponseView


load_dotenv()
OLLAMA_API_KEY = os.getenv("OLLAMA_API_KEY")
token_minha_api = os.getenv("MINHA_API_TOKEN")
url_minha_api = os.getenv("MINHA_API_URL")
model = os.getenv("IA_MODEL")


# ====================================================================
# MÓDULO DE COMANDOS DA IA
# ====================================================================
class NinoAICMD(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ==============================================================================
    # /conversar (O equivalente ao DM, mas no Servidor)
    # ==============================================================================
    @app_commands.command(name="conversar", description="🧠 | Converse com a Inteligência Artificial do Nino!")
    @app_commands.describe(mensagem="O que quer dizer ao Nino?", ocultar="Ocultar a resposta para os outros?")
    @app_commands.choices(ocultar=[discord.app_commands.Choice(name='Sim', value=1), discord.app_commands.Choice(name='Não', value=0)])
    @app_commands.user_install()
    @app_commands.allowed_contexts(guilds=True, dms=False, private_channels=True)
    async def chat_with_ai(self, interaction: discord.Interaction, mensagem: str, ocultar: discord.app_commands.Choice[int] = None):
        
        is_ephemeral = True if (ocultar and ocultar.value == 1) else False
        await interaction.response.defer(ephemeral=is_ephemeral)

        if interaction.guild:
            canais_permitidos = await FuncsUtillities.taking_channel_permission_for_ai(server_id=interaction.guild.id)
            if canais_permitidos and interaction.channel.id not in canais_permitidos:
                return await interaction.followup.send("❌ Este canal não está autorizado para interações de IA. Peça a um administrador para usar `/configurar_ia`.", ephemeral=True)

        manager = AiManager(self.bot)

        # Checagem de Banimento via Manager
        guild_id = interaction.guild.id if interaction.guild else None
        ban_embed = await manager.verify_bans(interaction.user.id, guild_id)
        if ban_embed:
            return await interaction.followup.send(embed=ban_embed, ephemeral=True)

        # Checagem de Energia via Manager
        energy_view = await manager.verify_energy(interaction.user)
        if energy_view:
            return await interaction.followup.send(view=energy_view, ephemeral=True)

        class MensagemFalsa:
            def __init__(self, autor, conteudo):
                self.author = autor
                self.content = conteudo
                self.attachments = []
                self.role_mentions = []
                self.components = []
            def is_system(self): 
                return False

        mensagens_brutas = [MensagemFalsa(interaction.user, mensagem)]

        try:
            (mensagens, fontes, think, acoes, arquivos) = await manager.generate_response(
                channel=interaction.channel,
                user=interaction.user,
                raw_messages=mensagens_brutas,
                local_context="comando_servidor" if interaction.guild else "comando_dm"
            )

            for i, pedaco in enumerate(mensagens):
                fontes_tela = fontes if i == len(mensagens) - 1 else None
                await interaction.followup.send(view=AIResponseView(response_text=pedaco, sources=fontes_tela), ephemeral=is_ephemeral)

            await manager.consume_energy(interaction.user.id)

        except Exception as e:
            print(f"Erro AI Command: {e}")
            await interaction.followup.send("Tive um problema cognitivo ao processar isto...", ephemeral=True)


    # ==============================================================================
    # /resumir (Inteligência de Canal)
    # ==============================================================================
    @app_commands.command(name='resumir', description='📄 | Resume as últimas 50 mensagens deste canal.')
    @app_commands.guild_only()
    async def short_channel_context(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
            
        try:
            texto_bruto = ""
            
            # Acessa as últimas 50 mensagens do canal
            async for msg in interaction.channel.history(limit=50):
                
                # Ignora avisos do sistema (fixações, entradas, etc)
                if msg.is_system():
                    continue
                
                texto_limpo = ""
                
                # Se a mensagem for de um usuário comum (NÃO for o bot)
                if msg.author.id != self.bot.user.id:
                    texto_limpo = msg.content
                    
                    # Se tiver texto, vamos limpar as menções ao bot
                    if texto_limpo:
                        texto_limpo = texto_limpo.replace(f"<@{self.bot.user.id}>", self.bot.user.display_name)
                        texto_limpo = texto_limpo.replace(f"<@!{self.bot.user.id}>", self.bot.user.display_name)
                        
                        for role in msg.role_mentions:
                            if role.is_bot_managed() or role.name == self.bot.user.name:
                                texto_limpo = texto_limpo.replace(f"<@&{role.id}>", self.bot.user.display_name)
                
                # Se a mensagem for do próprio bot (O Nino)
                else:
                    # Tenta pegar o texto das caixas visuais (componentes)
                    if msg.components:
                        componente_principal = msg.components[0]
                        
                        # Verifica se não é uma Action Row e se tem texto
                        if str(componente_principal.type) != "ComponentType.action_row" and hasattr(componente_principal, "content"):
                            texto_limpo = str(componente_principal.content)
                            
                        # Se for Action Row, olha o que tem dentro dela (os filhos)
                        elif hasattr(componente_principal, "children") and len(componente_principal.children) > 0:
                            primeiro_filho = componente_principal.children[0]
                            if hasattr(primeiro_filho, "content"):
                                texto_limpo = str(primeiro_filho.content)
                    
                    # Se não achou nada nos componentes, pega o texto normal se existir
                    if not texto_limpo and msg.content:
                        texto_limpo = msg.content
                
                # Se no final de tudo conseguirmos algum texto, salvamos no resumo
                if texto_limpo:
                    hora = msg.created_at.strftime('%d/%m/%Y - %H:%M')
                    # Adiciona a nova mensagem no começo do texto bruto
                    texto_bruto = f"[{hora}] {msg.author.display_name}: {texto_limpo}\n" + texto_bruto
            
            # Verifica se sobrou alguma coisa para resumir
            if not texto_bruto:
                return await interaction.followup.send('Não há mensagens recentes com texto legível para resumir.')

            instrucao = f"Você é um assistente. Resuma este histórico de chat em um texto detalhado. Não use título principal.\n\nHISTÓRICO:\n{texto_bruto}"
            
            # Envia para a Inteligência Artificial processar
            resposta = await self.ollama_client.chat(
                model=model,
                messages=[{"role": "user", "content": instrucao}],
            )

            # Monta o cartão visual com a resposta
            embed = discord.Embed(
                title='RESUMO DO CHAT',
                description=resposta.message.content[:4000],
                color=discord.Colour.blurple()
            )
            embed.set_footer(text='Gerado por IA. Pode conter imprecisões.')
            await interaction.followup.send(embed=embed, ephemeral=True)

        except Exception as e:
            print(f"Erro no resumo: {e}")
            await interaction.followup.send('Humm, ocorreu um erro na análise do chat.')


    # ==============================================================================
    # /configurar_ia (Configuração de Canais com Atualização de Embed)
    # ==============================================================================
    @app_commands.command(name="configurar_ia", description="⚙️ | Permita que o Nino converse em canais do seu servidor.")
    @app_commands.default_permissions(manage_channels=True)
    async def configure_community_for_ai(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        # Busca no Banco de Dados: Quais canais já estão autorizados hoje?
        canais_salvos = await FuncsUtillities.taking_channel_permission_for_ai(server_id=interaction.guild.id)
        if not canais_salvos:
            canais_salvos = []

        # Painel Inicial (O menu principal que o administrador vê)
        embed_painel = discord.Embed(
            title="⚙️ Painel de Configuração da IA",
            description="Escolha no menu abaixo em quais canais eu poderei ler as mensagens e interagir com os membros utilizando a Inteligência Artificial.",
            color=discord.Color.blurple()
        )

        if canais_salvos:
            mencoes_atuais = " ".join([f"<#{cid}>" for cid in canais_salvos])
            embed_painel.add_field(name="📺 Canais Autorizados Atualmente:", value=mencoes_atuais, inline=False)
        else:
            embed_painel.add_field(name="📺 Canais Autorizados Atualmente:", value="*Nenhum canal foi autorizado ainda. Estou totalmente silencioso neste servidor.*", inline=False)

        embed_painel.set_footer(text="Pode marcar ou desmarcar os canais diretamente na caixa de seleção.")

        # Classe da Interface
        class ChannelsSelections(discord.ui.View):
            def __init__(self, canais_pre_selecionados: list):
                super().__init__(timeout=180)

                self.select_canais = discord.ui.ChannelSelect(
                    placeholder="Selecione os canais liberados para a IA. (Max: 25)",
                    channel_types=[discord.ChannelType.text, discord.ChannelType.public_thread],
                    min_values=1, 
                    max_values=25,
                    row=0
                )
                
                if canais_pre_selecionados:
                    self.select_canais.default_values = [discord.Object(id=int(cid)) for cid in canais_pre_selecionados]

                self.select_canais.callback = self.select_callback
                self.add_item(self.select_canais)

                self.btn_revogar = discord.ui.Button(label="Limpar seleção", style=discord.ButtonStyle.red, emoji="🗑️", row=1)
                self.btn_revogar.callback = self.clear_channels
                self.add_item(self.btn_revogar)

            # ========================================================
            # ATUALIZAÇÃO: SALVAR AS ALTERAÇÕES DO MENU
            # ========================================================
            async def select_callback(self, i: discord.Interaction):
                # Se o usuário desmarcar todas as caixas, avisamos para marcar pelo menos uma
                if not self.select_canais.values:
                    embed_aviso = discord.Embed(
                        title="⚠️ Atenção",
                        description="Você precisa selecionar pelo menos um canal! Se deseja remover todos, utilize o botão 'Limpar seleção' abaixo.",
                        color=discord.Color.yellow()
                    )
                    # Usa ephemeral para mandar só para o usuário, sem fechar o menu
                    return await i.followup.send(embed=embed_aviso, ephemeral=True)

                # Pega a lista de IDs selecionados
                ids = [canal.id for canal in self.select_canais.values]
                
                async with aiohttp.ClientSession() as session:
                    sending_data = {
                        "sid": interaction.guild.id,
                        "cids": ids
                    }
                    async with session.post(f"{url_minha_api}/nino/servidor/canais-permitidos-ia", headers={"Authorization": token_minha_api}, json=sending_data) as response:
                        if response.status != 200:
                            return await interaction.followup.send(f"Opa, tivemos um erro ao tentar enviar os canais para serem salvos ({response.status}).", ephemeral=True)
                        
                
                mencoes = " ".join([canal.mention for canal in self.select_canais.values])
                
                embed_sucesso = discord.Embed(
                    title="✅ Configuração Salva com Sucesso!",
                    description="O painel foi fechado e a IA já pode conversar nos canais abaixo.",
                    color=discord.Color.green()
                )
                embed_sucesso.add_field(name="📺 Canais Ativos:", value=mencoes, inline=False)
                
                await i.response.edit_message(embed=embed_sucesso, view=None)

            # ========================================================
            # ATUALIZAÇÃO: BOTÃO DE LIMPAR SELEÇÃO
            # ========================================================
            async def clear_channels(self, i: discord.Interaction):
                
                async with aiohttp.ClientSession() as session:
                    async with session.delete(f"{url_minha_api}/nino/servidor/canais-permitidos-ia/{interaction.guild.id}", headers={"Authorization": token_minha_api}) as response:
                        if response.status != 200:
                            return await interaction.followup.send(f"Opa, tivemos um erro ao tentar limpar os canais permitidos ({response.status}).", ephemeral=True)
                 
                
                embed_limpo = discord.Embed(
                    title="🗑️ Seleção Limpa",
                    description="Todas as permissões foram apagadas. A IA não conversará em nenhum lugar deste servidor até ser configurada novamente.",
                    color=discord.Color.red()
                )
                
                await i.response.edit_message(embed=embed_limpo, view=None)

        await interaction.followup.send(embed=embed_painel, view=ChannelsSelections(canais_salvos))


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Comandos de Inteligência Artificial carregados com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(NinoAICMD(bot))