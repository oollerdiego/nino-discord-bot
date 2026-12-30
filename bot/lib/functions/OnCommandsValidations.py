import os

import discord
from discord import app_commands
from lib.functions import FuncsErrorTreatments
import aiohttp
from dotenv import load_dotenv

load_dotenv()
url_minha_api = os.getenv("MINHA_API_URL")
token_minha_api = os.getenv("MINHA_API_TOKEN")

class FuncsValidations:
    """Classe responsável por agrupar as validações e tratamentos de erros globais do bot."""

    @staticmethod
    async def check_bans(interaction: discord.Interaction):
        """Verifica se o utilizador está banido ou se precisa de ser registado antes de usar o comando."""

        if interaction.user.id == 0:
            return True
        
        if interaction.guild:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{url_minha_api}/nino/servidor/banido/{interaction.guild.id}", headers={"Authorization": token_minha_api}) as response:
                    if response.status != 200:
                        print(f"Erro ao recuperar servidor banido ({response.status}).")
                        return True
                    
                    data: dict = await response.json()
                    is_banned = data.get("is_banned")
                    if is_banned:
                        reason = data.get("reason")
                        ban_date = data.get("ban_date")
                        raise FuncsErrorTreatments.OriginBanned(reason, ban_date)

        async with aiohttp.ClientSession() as session:
            async with session.get(f"{url_minha_api}/nino/perfil/banido/{interaction.user.id}", headers={"Authorization": token_minha_api}) as response:
                if response.status != 200:
                    print(f"Erro ao recuperar usuário banido ({response.status}).")
                    return True
                
                data: dict = await response.json()
                is_banned = data.get("is_banned")
                if is_banned:
                    reason = data.get("reason")
                    ban_date = data.get("ban_date")
                    raise FuncsErrorTreatments.OriginBanned(reason, ban_date[:-10])
        
        return True

    @staticmethod
    async def central_de_erros(interaction: discord.Interaction, error: app_commands.AppCommandError):
        """Recebe qualquer erro que aconteça nos comandos e envia a resposta visual adequada."""
        embed = None
        
        # O 'match' funciona como um "Se o erro for X, faz Y"
        match error:
            case FuncsErrorTreatments.OriginBanned() as e:  
                embed = FuncsErrorTreatments.CommandErrorBanned(e.reason, e.ban_date).embed()
                
            case app_commands.MissingPermissions() as e:
                perm_faltante = e.missing_permissions[0]
                embed = FuncsErrorTreatments.CommandsErrorUserPermission(missing_permission=perm_faltante).embed()
                
            case app_commands.BotMissingPermissions() as e:
                perm_faltante = e.missing_permissions[0]
                embed = FuncsErrorTreatments.CommandsErrorAppPermission(missing_permission=perm_faltante).embed()
                
            case FuncsErrorTreatments.CommandUnavailable() as e:
                embed = e.embed()
                
            case _:
                # Se for um erro desconhecido, imprime no terminal e cria uma embed genérica
                print(f"ERRO CRÍTICO: {error}")
                # Usamos interaction.client para aceder ao bot sem precisar de importar a variável bot
                embed = discord.Embed(
                    title="<:InteractionFail:0> ERRO AO PROCESSAR COMANDO", 
                    description=f"Parece que esse comando apresentou uma falha, verifique as **permissões** e a **Hierarquia do cargo** do {interaction.client.user.mention} e tente novamente. Se persistir, não hesite em contatar o suporte!", 
                    color=discord.Color.red()
                )

        # Se alguma embed foi gerada, envia para o utilizador de forma invisível (ephemeral)
        if embed:
            if interaction.response.is_done():
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.response.send_message(embed=embed, ephemeral=True)