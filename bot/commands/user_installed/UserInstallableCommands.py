import random
import os
from datetime import datetime

import discord
import aiohttp
from discord import app_commands
from discord.ext import commands

from lib.functions import MontagemDoPerfil, FuncsErrorTreatments

token_minha_api = os.getenv("MINHA_API_TOKEN")
url_minha_api = os.getenv("MINHA_API_URL")

# ====================================================================
# COMANDOS INSTALÁVEIS
# ====================================================================
class UsersInstalableCommands(commands.Cog):
    """Classe de comandos onde o usuário interage com outro usuário ou com o app"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot


    @app_commands.command(name="baixar-dados", description="🚩 | Requisita seus dados salvos no APP")
    @app_commands.user_install()
    async def download_data(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        try:
            # Obtenção de emblemas do usuário
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{url_minha_api}/nino/perfil/emblemas/{interaction.user.id}", headers={"Authorization": token_minha_api}) as response:
                    if response.status != 200:
                        return await interaction.response.send_message(f"Opa, houve um erro ao tentar recuperar os emblemas ({response.status}). Se persistir, contate o suporte.", ephemeral=True)
                    
                    data: dict = await response.json()
    
                    badges: list[dict] = data.get("badges")
    
                    text_badges_concatenation = ""
    
                    for badge_obj in badges:
                        text_badges_concatenation += f" {badge_obj["badge"]} - {badge_obj["gain_date"]}"

            profile_extar_attrs = await MontagemDoPerfil.UserProfile.user_profile_get_data(
                user=interaction.user,
                user_trigger=interaction.user,
                bot=self.bot,
            )

            data = profile_extar_attrs.user_data

            url_prestigios = f"{url_minha_api}/nino/perfil/prestigios-como-receptor/{interaction.user.id}"
            async with aiohttp.ClientSession() as session:
                async with session.get(url=url_prestigios, headers={"Authorization": token_minha_api}) as response:
                    if response.status != 200:
                        # Erro específico se o perfil carregar, mas os prestígios falharem
                        return await interaction.response.send_message(f"Opa, houve um problema ao tentar recuperar seus prestígios. ({response.status})", ephemeral=True)

                    received_prestiges: dict = await response.json()
                    received_prestiges_list: list = received_prestiges.get("prestiges")


            async with aiohttp.ClientSession() as session:
                async with session.get(url=f"{url_minha_api}/nino/perfil/prestigios-como-remetente/{interaction.user.id}", headers={"Authorization": token_minha_api}) as response:
                    if response.status != 200:
                        return await interaction.response.send_message(f"Opa, tivemos um problema ao verificar os prestígios ({response.status}). Se persistir, avise a equipe.", ephemeral=True)
                    
                    gave_prestiges: dict = await response.json()
                    gave_prestiges_list: list = gave_prestiges.get("prestiges")
                    
            # Chama a função que organiza os dados do usuário
            dados_usuario = {
                "id": interaction.user.id,
                "username": interaction.user.name,
                "discriminator": interaction.user.discriminator,
                "user_avatar": interaction.user.display_avatar.url if interaction.user.display_avatar else None,
                "created_at": interaction.user.created_at.isoformat(),
                "joined_at_server": interaction.user.joined_at.isoformat() if hasattr(interaction.user, 'joined_at') and interaction.user.joined_at else None,
                "bot": interaction.user.bot,
                "user_flags": interaction.user.public_flags.value if hasattr(interaction.user, 'public_flags') else None,
                "user_mention": interaction.user.mention,
                "user_badges": text_badges_concatenation,
                "about_user": data[1],
                "user_banner_url": data[2],
                "profile_color": data[3],
                "user_experience": data[4],
                "user_prestiges_count": data[5],
                "user_prestiges_received": received_prestiges_list,
                "user_prestiges_sent": gave_prestiges_list
            }

            # Converte o dicionário em uma string JSON formatada
            import json
            dados_json = json.dumps(dados_usuario, indent=4, ensure_ascii=False)

            # Cria um arquivo temporário para enviar como anexo
            from io import BytesIO
            arquivo_temporario = BytesIO(dados_json.encode('utf-8'))
            arquivo_temporario.seek(0)  # Move o cursor para o início do arquivo

            # Envia a mensagem com o anexo
            await interaction.followup.send(
                content=f"### {interaction.user.mention}, aqui estão seus dados salvos no APP:",
                file=discord.File(fp=arquivo_temporario, filename="dados_usuario.json"),
                ephemeral=True
            )

        except Exception as e:
            print(f"Erro ao baixar dados do usuário {interaction.user.id}: {e}")


    @app_commands.command(name="convidar", description="🦉 | Receba um convite do App e do Servidor Oficial!")
    @app_commands.user_install()
    async def invite(self, interaction: discord.Interaction):
        # Texto limpo e direto
        mensagem = (
            f"### {interaction.user.mention}, obrigado por me escolher para ser seu companheiro!\n"
            "Seguem os links úteis para você sobre mim:\n\n"
            "**App** - https://discord.com/oauth2/authorize?client_id=0\n"
            "**Discovery** - https://discord.com/discovery/applications/0\n"
            "**Support** - https://discord.gg/SEU-CONVITE"
        )
        await interaction.response.send_message(mensagem, ephemeral=True)


    @app_commands.command(name='ver_perfil', description='📖 | Mostra o perfil de um usuário no Nino')
    @app_commands.user_install()
    @app_commands.allowed_contexts(guilds=True, dms=False, private_channels=True)
    @app_commands.describe(user='Membro que deseja ver o perfil')
    async def see_profiles(self, interaction: discord.Interaction, user: discord.User = None):
        await interaction.response.defer()

        # Se o usuário não marcou ninguém, ele vê o próprio perfil
        alvo = user or interaction.user

        # Chama a classe que organizamos anteriormente
        perfil = await MontagemDoPerfil.UserProfile.user_profile_get_data(
            user=alvo, 
            user_trigger=interaction.user, 
            bot=self.bot
        )
        await interaction.followup.send(view=perfil)


    @app_commands.command(name='ping', description='🚩 | Mostra a latência do BOT')
    @app_commands.user_install()
    @app_commands.allowed_contexts(guilds=False, dms=False, private_channels=True)
    async def ping(self, interaction: discord.Interaction):
        # Não precisa de defer() para mensagens tão simples e rápidas
        latencia = round(self.bot.latency * 1000)
        await interaction.response.send_message(f'**pong!**\n`{latencia}ms`', ephemeral=True)


    @app_commands.command(name='feedback', description='🚨 | Dê um feedback, relate bugs e faça denúncias!')
    @app_commands.user_install()
    @app_commands.allowed_contexts(guilds=False, dms=False, private_channels=True)
    @app_commands.describe(comment='Mensagem para o suporte!', image='Imagem que deseja enviar, se tiver.')
    async def do_feedback_users(self, interaction: discord.Interaction, comment: str, image: discord.Attachment = None):
        await interaction.response.defer(ephemeral=True)

        support_server = self.bot.get_guild(0)
        # Trava de segurança: Se o bot não achar o servidor, ele avisa em vez de travar
        if not support_server:
            return await interaction.followup.send("Não consegui contatar o servidor de suporte no momento.")

        feedback_channel = support_server.get_channel(0)
        if not feedback_channel:
            return await interaction.followup.send("O canal de feedback está indisponível.")

        created = f"<t:{int(interaction.user.created_at.timestamp())}:F>"

        embed_user = discord.Embed(
            title='USUÁRIO',
            description=f'### {interaction.user.mention} / {interaction.user.display_name}\n-# @{interaction.user.name} • {interaction.user.id}\n### Criação da conta:\n{created}',
            color=discord.Colour.brand_red(),
        )
        # Correção: extraindo a URL do avatar com segurança
        if interaction.user.display_avatar:
            embed_user.set_thumbnail(url=interaction.user.display_avatar.url)

        embed_comment = discord.Embed(
            title='COMENTÁRIO',
            description=comment,
            color=discord.Colour.brand_red()
        )

        embeds_para_enviar = [embed_user, embed_comment]

        # Correção do anexo: extraindo a URL da imagem
        if image:
            embed_image = discord.Embed(title='IMAGEM ANEXADA', color=discord.Colour.brand_red())
            embed_image.set_image(url=image.url)
            embeds_para_enviar.append(embed_image)

        await interaction.followup.send('## *FEEDBACK ENVIADO*', embeds=embeds_para_enviar)
        await feedback_channel.send('## *NOVO FEEDBACK RECEBIDO*', embeds=embeds_para_enviar)


    @app_commands.command(name='escolha', description="🦉 | Está em dúvida? Deixe-me escolher por você!")
    @app_commands.user_install()
    @app_commands.allowed_contexts(guilds=False, dms=False, private_channels=True)
    @app_commands.describe(terms='Digite os termos a serem escolhidos, separando-os por vírgula ","')
    async def roulette(self, interaction: discord.Interaction, terms: str):
        await interaction.response.defer()

        # Limpeza inteligente: divide pela vírgula e remove espaços vazios acidentais
        cwords = [palavra.strip() for palavra in terms.split(',') if palavra.strip()]

        if len(cwords) < 2:
            embed_erro = discord.Embed(
                title="POUCOS ITENS",
                description="Eu preciso de pelo menos **duas opções** separadas por vírgula para poder escolher algo!",
                color=discord.Colour.brand_red()
            )
            return await interaction.followup.send(embed=embed_erro)

        if len(cwords) > 20:
            embed_erro = discord.Embed(
                title="MUITOS ITENS",
                description="Opa, por favor adicione menos itens. **20 itens** é o máximo que posso aceitar >:(",
                color=discord.Colour.brand_red()
            )
            return await interaction.followup.send(embed=embed_erro)

        escolha_vencedora = random.choice(cwords)

        embed_sucesso = discord.Embed(
            title="EU ESCOLHO!",
            description=f"Entre as opções fornecidas...\nEu escolho...\n### - ||{escolha_vencedora}||",
            color=discord.Colour.blue()
        )
        await interaction.followup.send(embed=embed_sucesso)


    @commands.Cog.listener()
    async def on_ready(self):
        print("[USERS] Comandos instalados do Nino carregados com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(UsersInstalableCommands(bot))