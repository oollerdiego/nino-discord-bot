from datetime import datetime, timedelta
import asyncio
import os

import discord
from discord import app_commands
from discord.ext import commands
import aiohttp
from dotenv import load_dotenv

load_dotenv()
url_minha_api = os.getenv("MINHA_API_URL")
token_minha_api = os.getenv("MINHA_API_TOKEN")


# CLASSE DO MODAL PARA AGENDAR MENSAGEM
class ScheduleModal(discord.ui.Modal, title='Agendar Mensagem'):
    def __init__(self, cog, autor_nome: str, autor_foto: str):
        super().__init__()
        self.cog = cog
        self.autor_nome = autor_nome
        self.autor_foto = autor_foto

    # Campo 1: Seleção de Canal
    canal = discord.ui.Label(
        text='Canal de Envio',
        description='Selecione onde a mensagem será publicada.',
        component=discord.ui.ChannelSelect(
            placeholder='Selecione o Canal...',
            channel_types=[discord.ChannelType.text, discord.ChannelType.news],
            min_values=1,
            max_values=1
        )
    )

    # Campo 2: A Mensagem
    mensagem = discord.ui.Label(
        text='Sua Mensagem',
        component=discord.ui.TextInput(
            style=discord.TextStyle.paragraph,
            placeholder='Digite sua mensagem aqui com quebras de linha...',
            required=True
        )
    )

    # Campo 3: Hora do Envio
    hora = discord.ui.Label(
        text='Hora do Envio (0 a 23)',
        component=discord.ui.TextInput(
            style=discord.TextStyle.short,
            placeholder='Ex: 14',
            min_length=1,
            max_length=2,
            required=True
        )
    )

    # Campo 4: Minuto do Envio
    minuto = discord.ui.Label(
        text='Minuto do Envio (0 a 59)',
        component=discord.ui.TextInput(
            style=discord.TextStyle.short,
            placeholder='Ex: 30',
            min_length=1,
            max_length=2,
            required=True
        )
    )

    # Campo 5: Checkbox do Webhook
    webhook = discord.ui.Label(
        text='Disfarçar Mensagem (Webhook)?',
        description='Usa sua foto e nick para identidade.',
        component=discord.ui.Checkbox(default=False)
    )

    async def on_submit(self, interaction: discord.Interaction):
        canal_selecionado = self.canal.component.values[0]
        canal_real: discord.TextChannel = self.cog.bot.get_channel(canal_selecionado.id)

        if not canal_real:
            return await interaction.response.send_message("❌ Não consegui encontrar o canal selecionado!", ephemeral=True)

        usar_webhook = self.webhook.component.value

        # Puxa os valores digitados nas caixas de texto
        val_hora = self.hora.component.value.strip()
        val_minuto = self.minuto.component.value.strip()
        texto_mensagem = self.mensagem.component.value

        # Tenta converter os textos digitados em números inteiros reais para validar
        try:
            hora_int = int(val_hora)
            minuto_int = int(val_minuto)
        except ValueError:
            return await interaction.response.send_message("❌ A hora e o minuto precisam ser apenas números inteiros!", ephemeral=True)

        # Valida se os números estão dentro do padrão de um relógio
        if hora_int < 0 or hora_int > 23:
            return await interaction.response.send_message("❌ A hora precisa ser um número entre 0 e 23!", ephemeral=True)
        
        if minuto_int < 0 or minuto_int > 59:
            return await interaction.response.send_message("❌ O minuto precisa ser um número entre 0 e 59!", ephemeral=True)

        # Faz o cálculo do tempo de espera com base no horário do relógio
        agora = datetime.now()
        hora_alvo = agora.replace(hour=hora_int, minute=minuto_int, second=0, microsecond=0)

        # Se o horário escolhido já passou hoje, o Nino agenda para o dia seguinte automaticamente
        if hora_alvo < agora:
            hora_alvo += timedelta(days=1)

        segundos_espera = (hora_alvo - agora).total_seconds()

        # Dispara a tarefa em segundo plano
        self.cog.bot.loop.create_task(
            self.cog.esperar_e_enviar(
                canal_real, 
                texto_mensagem, 
                segundos_espera, 
                usar_webhook, 
                self.autor_nome, 
                self.autor_foto
            )
        )

        embed = discord.Embed(
            title="✅ Mensagem Agendada!",
            description=f"A mensagem foi programada para {canal_real.mention} e será enviada às {hora_int:02d}:{minuto_int:02d}.",
            color=discord.Colour.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class ActionsCommands(commands.Cog):
    def __init__(self, bot: commands.Bot):
        super().__init__()
        self.bot = bot
    
    actions_group = discord.app_commands.Group(name="actions", description="Realize ações automáticas com o Nino.")


    @actions_group.command(name="agendar-mensagem", description="Programa uma mensagem para o futuro usando formulário.")
    @app_commands.default_permissions(administrator=True)
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.checks.bot_has_permissions(administrator=True)
    async def schedule_message(self, interaction: discord.Interaction):
        nome_autor = interaction.user.display_name
        foto_autor = interaction.user.display_avatar.url

        modal = ScheduleModal(
            cog=self, 
            autor_nome=nome_autor, 
            autor_foto=foto_autor
        )
        await interaction.response.send_modal(modal)

    # FUNÇÃO DE ESPERA E ENVIO
    async def esperar_e_enviar(self, canal: discord.TextChannel, mensagem: str, segundos: float, usar_webhook: bool, nome: str, foto: str):
        await asyncio.sleep(segundos)
        
        try:
            if usar_webhook:
                webhooks_do_canal = await canal.webhooks()
                webhook_nino = discord.utils.get(webhooks_do_canal, name="Nino Webhook")
                
                if not webhook_nino:
                    webhook_nino = await canal.create_webhook(name="Nino Webhook")
                
                await webhook_nino.send(
                    content=mensagem,
                    username=nome,
                    avatar_url=foto
                )
            else:
                await canal.send(mensagem)
                
        except discord.HTTPException as e:
            print(f"Erro ao enviar mensagem agendada: {e}")


    # Classe que constrói a Interface Visual (Menu)
    class AutoPublishSelections(discord.ui.View):
        def __init__(self, canais_pre_selecionados: list):
            super().__init__(timeout=180)
            
            # Aqui configuramos a URL e o Token da sua API
            self.url_api = url_minha_api
            self.headers = {"Authorization": token_minha_api}

            # Cria o menu de seleção focado APENAS em canais de Anúncios (news)
            self.select_canais = discord.ui.ChannelSelect(
                placeholder="Selecione os canais de Anúncios. (Max: 25)",
                channel_types=[discord.ChannelType.news],
                min_values=0, 
                max_values=25,
                row=0
            )
            
            # Se a API já devolveu canais salvos, deixa eles marcados na tela
            if canais_pre_selecionados:
                self.select_canais.default_values = [discord.Object(id=int(cid)) for cid in canais_pre_selecionados]

            self.select_canais.callback = self.select_callback
            self.add_item(self.select_canais)

            # Botão vermelho para limpar tudo
            self.btn_revogar = discord.ui.Button(label="Limpar seleção", style=discord.ButtonStyle.red, emoji="🗑️", row=1)
            self.btn_revogar.callback = self.clear_channels
            self.add_item(self.btn_revogar)

        # Evento: Quando o usuário clica no menu de seleção
        async def select_callback(self, i: discord.Interaction):
            # Se desmarcar tudo, pede para usar o botão de limpar
            if not self.select_canais.values:
                embed_aviso = discord.Embed(
                    title="⚠️ Atenção",
                    description="Para remover todos os canais, utilize o botão 'Limpar seleção' abaixo.",
                    color=discord.Color.yellow()
                )
                return await i.response.send_message(embed=embed_aviso, ephemeral=True)

            # Extrai os IDs dos canais selecionados na tela
            ids = [canal.id for canal in self.select_canais.values]
            
            # Envia a nova lista para a API (POST)
            dados_para_enviar = {"sid": i.guild.id, "cids": ids}
            async with aiohttp.ClientSession() as session:
                async with session.post(f"{self.url_api}/nino/servidor/auto-publicar", json=dados_para_enviar, headers=self.headers) as response:
                    if response.status == 200:
                        mencoes = " ".join([canal.mention for canal in self.select_canais.values])
                        embed_sucesso = discord.Embed(
                            title="✅ Configuração Salva!",
                            description="As mensagens enviadas nos canais abaixo serão publicadas automaticamente.",
                            color=discord.Color.green()
                        )
                        embed_sucesso.add_field(name="📺 Canais Ativos:", value=mencoes, inline=False)
                        await i.response.edit_message(embed=embed_sucesso, view=None)
                    else:
                        await i.response.send_message("❌ Erro ao comunicar com a API.", ephemeral=True)

        # Evento: Quando o usuário clica no botão "Limpar seleção"
        async def clear_channels(self, i: discord.Interaction):
            async with aiohttp.ClientSession() as session:
                # Chama a rota DELETE da API
                async with session.delete(f"{self.url_api}/nino/servidor/auto-publicar/{i.guild.id}", headers=self.headers) as response:
                    if response.status == 200:
                        embed_limpo = discord.Embed(
                            title="🗑️ Seleção Limpa",
                            description="A publicação automática foi desativada em todos os canais deste servidor.",
                            color=discord.Color.red()
                        )
                        await i.response.edit_message(embed=embed_limpo, view=None)
                    else:
                        await i.response.send_message("❌ Erro ao comunicar com a API.", ephemeral=True)


    @actions_group.command(name="auto-publicar", description="Define canais de anúncios para publicação automática de mensagens!")
    @app_commands.default_permissions(manage_channels=True, manage_messages=True)
    @app_commands.checks.has_permissions(manage_channels=True, manage_messages=True)
    @app_commands.checks.bot_has_permissions(manage_channels=True, manage_messages=True)
    async def set_auto_publish_channel(self, interaction: discord.Interaction):
        # Como removemos as opções da linha de comando, ele fica vazio (sem parâmetros)
        await interaction.response.defer(ephemeral=True)
        
        canais_salvos = []

        # Consulta a API para saber quais canais já estão configurados
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{url_minha_api}/nino/servidor/auto-publicar/{interaction.guild.id}", headers={"Authorization": token_minha_api}) as response:
                if response.status == 200:
                    dados = await response.json()
                    canais_salvos = dados.get("cids", [])

        # Monta a tela inicial do Painel
        embed_painel = discord.Embed(
            title="⚙️ Painel de Auto-Publicação",
            description="Selecione abaixo em quais canais o Nino deve publicar automaticamente as mensagens de anúncio.",
            color=discord.Color.blurple()
        )

        if canais_salvos:
            mencoes_atuais = " ".join([f"<#{cid}>" for cid in canais_salvos])
            embed_painel.add_field(name="📺 Canais Atuais:", value=mencoes_atuais, inline=False)
        else:
            embed_painel.add_field(name="📺 Canais Atuais:", value="*Nenhum canal configurado ainda.*", inline=False)

        # Envia a tela chamando a Classe que criamos acima
        await interaction.followup.send(embed=embed_painel, view=self.AutoPublishSelections(canais_salvos))

    # EVENTOS DE ESCUTA
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or not message.channel.is_news() or message.author == self.bot.user:
            return

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{url_minha_api}/nino/servidor/auto-publicar/{message.guild.id}", headers={"Authorization": token_minha_api}) as response:
                    if response.status == 200:
                        dados = await response.json()
                        canais_salvos = dados.get("cids", [])
                
                        if message.channel.id in canais_salvos:
                            await message.publish()
                        
        except discord.HTTPException:
            pass 
        except Exception as e:
            print("Erro no auto-publish:", e)


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Comandos de AÇÕES carregados com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(ActionsCommands(bot))