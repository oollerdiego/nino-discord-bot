import os

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

from lib.functions import MontagemDoPerfil

# ====================================================================
# CONFIGURAÇÕES E VARIÁVEIS
# ====================================================================
load_dotenv()

# Captura o token de forma segura
token_minha_api = os.getenv("MINHA_API_TOKEN")
url_minha_api = os.getenv("MINHA_API_URL")

if not token_minha_api:
    print("[AVISO] O Token da API (MINHA_API_TOKEN) não foi encontrado no arquivo .env!")


# ====================================================================
# COMANDOS DE SERVIDOR (GUILDAS)
# ====================================================================
class UsersCommands(commands.Cog): 
    """Classe de comandos onde membros interagem com outros membros"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    member_group = app_commands.Group(name="user", description="Use comandos sociais por aqui!")

    @member_group.command(name="avatar", description="🖼 | Mostra o avatar de um membro.")
    @app_commands.describe(member="Escolha um usuário alvo.")
    async def pick_avatar(self, interaction: discord.Interaction, member: discord.Member):
        await interaction.response.defer()

        embed = discord.Embed(
            title="",
            description=f"**🖼 | AVATAR DE {member.mention}**",
            color=discord.Colour.random(),
        )
        
        # Extrai a URL com segurança para evitar o erro do objeto Asset
        if member.display_avatar:
            embed.set_image(url=member.display_avatar.url)

        await interaction.followup.send('### *AVATAR DE MEMBRO*', embed=embed)


    @member_group.command(name='perfil', description='📖 | Mostra o perfil de um usuário, no Nino')
    @app_commands.describe(user='Seleciona um usuário para obter informação.')
    async def show_user_profile(self, interaction: discord.Interaction, user: discord.User = None):
        await interaction.response.defer()

        # Se não enviou ninguém, assume que é o próprio utilizador a pedir
        alvo = user or interaction.user

        perfil = await MontagemDoPerfil.UserProfile.user_profile_get_data(
            user=alvo, 
            user_trigger=interaction.user, 
            bot=self.bot
        )

        await interaction.followup.send(view=perfil)


    @member_group.command(name="penas", description="💰 | Veja quantas penas um membro tem nos sistemas do Nino!")
    async def see_feathers(self, interaction: discord.Interaction, member: discord.User = None):
        await interaction.response.defer(ephemeral=True)

        alvo = member or interaction.user
            
        try:
            async with aiohttp.ClientSession() as session:
                sending_data = {"uid": alvo.id}
                
                # Usa os cabeçalhos de forma segura, apenas se o token existir
                cabecalhos = {"Authorization": token_minha_api} if token_minha_api else {}

                async with session.post(f"{url_minha_api}/nino/carteira/obter", headers=cabecalhos, json=sending_data) as response:
                    if response.status == 200:
                        data = await response.json()
                        wallet: dict = data.get("user_wallet") if data else None
                        
                        if not wallet:
                            return await interaction.followup.send("Opa, a carteira deste utilizador parece estar vazia ou não foi encontrada.")
                    else:
                        return await interaction.followup.send(f"Opa, erro interno ao tentar obter penas. (Código: {response.status})")

            # Resolve a sintaxe da f-string com aspas simples e protege valores vazios com 0
            penas_normais = wallet.get('normal_feather', 0)
            penas_douradas = wallet.get('golden_feather', 0)
            penas_energia = wallet.get('energy_feather', 0)

            embed = discord.Embed(
                title="",
                description=(
                    f"## CARTEIRA - {alvo.mention}\n"
                    f"**<:feather_coin_icon:0> Penas: {penas_normais}\n"
                    f"<:golden_feather_coin_icon:0> Penas Douradas: {penas_douradas}\n"
                    f"<:energy_feather_coin_icon:0> Penas de Energia: {penas_energia}**\n"
                    f"-# <:red_clock_icon:0> Reset da Pena de Energia ocorre sempre a **meia noite.**"
                ),
                color=discord.Colour.brand_green()
            )

            await interaction.followup.send(embed=embed)
            
        except aiohttp.ClientError:
            # Captura o erro caso a API da Discloud esteja a reiniciar ou offline
            await interaction.followup.send("Não consegui ligar-me aos servidores da economia neste momento. Tente novamente mais tarde!")


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Comandos de USERS carregados com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(UsersCommands(bot))