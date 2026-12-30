import os
import sys
import importlib

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv
from ollama import AsyncClient

from lib.functions import FuncsUtillities, FuncsErrorTreatments


load_dotenv()
hf_url = os.getenv("URL_DO_HF")
hf_token = os.getenv("MEU_TOKEN_DO_HF")
token_minha_api = os.getenv("MINHA_API_TOKEN")
url_minha_api = os.getenv("MINHA_API_URL")

# ID do Servidor de Suporte
SUPPORT_GUILD_ID = discord.Object(id=0)


class PrivatedCommands(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ==============================================================================
    # VERIFICAÇÃO DE PERMISSÃO (Reutilizável)
    # ==============================================================================
    def is_manager(self, interaction: discord.Interaction) -> bool:
        # Usa a variável global inteligente que criámos no FuncsUtillities.py
        return interaction.user.id in FuncsUtillities.nino_managers
    
    # ==============================================================================
    # MOTOR DE RECARREGAMENTO DE ARQUIVOS
    # ==============================================================================
    async def _internal_reload_code(self):
        """Função auxiliar que recarrega Libs e Cogs sem reiniciar o bot"""
        module_path = "lib.functions"
        directory = "./lib/functions"
        for filename in os.listdir(directory):
            if filename.endswith(".py") and filename != "__init__.py":
                module_name = f"{module_path}.{filename[:-3]}"
                if module_name in sys.modules:
                    importlib.reload(sys.modules[module_name])
                else:
                    importlib.import_module(module_name)

        for item in os.listdir("commands"):
            if item.startswith("__") or item.endswith("__"):
                continue

            path_completo = os.path.join("commands", item)

            if os.path.isdir(path_completo):
                for file in os.listdir(path_completo):
                    if file.endswith(".py") and not file.startswith("__"):
                        try:
                            await self.bot.reload_extension(f'commands.{item}.{file[:-3]}')
                            print(f"✅ Carregado: commands.{item}.{file[:-3]}")
                        except Exception as e:
                            print(f"❌ Erro em {file}: {e}")

            elif item.endswith(".py"):
                try:
                    await self.bot.reload_extension(f'commands.{item[:-3]}')
                    print(f"✅ Carregado: commands.{item[:-3]}")
                except Exception as e:
                    print(f"❌ Erro em {item}: {e}")


    private_group = app_commands.Group(name="private", description="Gerenciamento do Nino", guild_ids=[SUPPORT_GUILD_ID.id])

    # ==============================================================================
    # SISTEMA: ATUALIZAR E REGISTRAR
    # ==============================================================================
    @private_group.command(name="sistema-reload", description="♻️ Apenas recarrega o código (Rápido)")
    async def reload_system(self, interaction: discord.Interaction):
        if not self.is_manager(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        
        try:
            await self._internal_reload_code()
            await interaction.followup.send("✅ **Código Atualizado!** (Memória recarregada, sem Sync).")
        except Exception as e:
            print(f"Erro no reload: {e}")
            await interaction.followup.send(f"❌ Erro ao recarregar: `{e}`")


    @private_group.command(name="sistema-registrar", description="🌐 Recarrega código e Sincroniza comandos")
    async def register_commands(self, interaction: discord.Interaction):
        if not self.is_manager(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)

        await interaction.response.defer(ephemeral=True)

        try:
            await self._internal_reload_code()
            synced_global = await self.bot.tree.sync(guild=None)
            synced_local = await self.bot.tree.sync(guild=SUPPORT_GUILD_ID)
            
            await interaction.followup.send(
                f"🌎 **Registro Completo!**\n"
                f"1. Código Python recarregado.\n"
                f"2. `{len(synced_global)}` Comandos Globais sincronizados.\n"
                f"3. `{len(synced_local)}` Comandos Admin sincronizados no Suporte."
            )
        except Exception as e:
            print(f"Erro no registro: {e}")
            await interaction.followup.send(f"❌ Erro crítico: `{e}`")


    # ==============================================================================
    # GERENCIAMENTO DE STATUS
    # ==============================================================================
    @private_group.command(name="status-ia", description="Gera um novo status aleatório via AI✨")
    async def change_presence_ai(self, interaction: discord.Interaction):
        if not self.is_manager(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)

        await interaction.response.defer()

        # Trava de segurança para variáveis de ambiente da IA
        if not hf_url or not hf_token:
            return await interaction.followup.send("❌ As chaves da inteligência artificial não estão configuradas no .env!")

        try:
            cliente_seguro = AsyncClient(host=hf_url, headers={'Authorization': f'Bearer {hf_token}'})
            await cliente_seguro.pull(model='llama3.2')
            res = await cliente_seguro.chat(
                model='llama3.2', 
                messages=[{'role': 'user', 'content': "Crie uma pergunta baseada em alguma notícia para o usuário. Curta, até 15 palavras. Não dê a resposta. Apenas atice a curiosidade!"}]
            )
            new_status = res['message']['content']

            activity = discord.CustomActivity(name=new_status, emoji=":wumpus_holding_heart:")
            await self.bot.change_presence(activity=activity, status=discord.Status.online)
            
            await interaction.followup.send(f"✅ Status alterado para: **{new_status}**")
        except Exception as e:
            print(f"Erro na IA: {e}")
            await interaction.followup.send("Erro ao gerar status com IA. Tente novamente mais tarde.")


    @private_group.command(name="status-manual", description="Define um status manualmente")
    @app_commands.describe(texto="Defina um Status personalizado para o Nino!")
    async def change_presence_manual(self, interaction: discord.Interaction, texto: str):
        if not self.is_manager(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)

        activity = discord.CustomActivity(name=texto, emoji=":wumpus_holding_heart:")
        await self.bot.change_presence(status=discord.Status.online, activity=activity)
        await interaction.response.send_message(f"✅ Status definido manualmente para: `{texto}`", ephemeral=True)


    # ==============================================================================
    # BANIMENTOS (Nino Global Ban)
    # ==============================================================================
    @private_group.command(name="ban-user", description="Banir um usuário dos serviços do Nino")
    async def ban_user(self, interaction: discord.Interaction, user_id: str, reason: str):

        if not self.is_manager(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)

        try:
            uid = int(user_id)
            async with aiohttp.ClientSession() as session:
                sending_data = {
                    "uid": uid,
                    "reason": reason
                }
                async with session.post(f"{url_minha_api}/nino/perfil/banir", headers={"Authorization": token_minha_api}, json=sending_data) as response:
                    if response.status != 200:
                        return await interaction.response.send_message(f"Erro ao bani usuário dos sistemas do App ({response.status}).", ephemeral=True)
                    
                    embed = discord.Embed(title="🚫 Usuário Banido", description=f"**ID:** `{uid}`\n**Motivo:** {reason}", color=discord.Color.dark_red())
                    await interaction.response.send_message(embed=embed)

        except ValueError:
            return await interaction.response.send_message("❌ O ID fornecido não é um número válido.", ephemeral=True)
        except Exception as e:
            print(e)
            return await interaction.response.send_message("❌ Erro ao banir usuário.", ephemeral=True)


    @private_group.command(name="unban-user", description="Remover banimento de usuário")
    async def unban_user(self, interaction: discord.Interaction, user_id: str):
        if not self.is_manager(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)

        try:
            uid = int(user_id)
            async with aiohttp.ClientSession() as session:
                async with session.delete(f"{url_minha_api}/nino/perfil/desbanir/{uid}", headers={"Authorization": token_minha_api}) as response:
                    if response.status != 200:
                        return await interaction.response.send_message(f"Erro ao bani usuário dos sistemas do App ({response.status}).", ephemeral=True)
                    
            embed = discord.Embed(title=f"✅ Usuário desbanido!", description=f"**ID:** `{uid}`", color=discord.Color.brand_green())
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            print(e)
            await interaction.response.send_message("❌ Erro ao desbanir.", ephemeral=True)


    @private_group.command(name="ban-server", description="Banir um servidor inteiro do Nino")
    async def ban_server(self, interaction: discord.Interaction, server_id: str, reason: str):
        if not self.is_manager(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)

        try:
            sid = int(server_id)
            async with aiohttp.ClientSession() as session:
                sending_data = {
                    "sid": sid,
                    "reason": reason
                }
                async with session.post(f"{url_minha_api}/nino/servidor/banir", headers={"Authorization": token_minha_api}, json=sending_data) as response:
                    if response.status != 200:
                        return await interaction.response.send_message(f"Erro ao bani usuário dos sistemas do App ({response.status}).", ephemeral=True)
                    
            embed = discord.Embed(title="🚫 Servidor Banido", description=f"**ID:** `{sid}`\n**Motivo:** {reason}", color=discord.Color.dark_red())
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            print(e)
            await interaction.response.send_message("❌ Erro ao banir servidor.", ephemeral=True)
    

    @private_group.command(name="unban-server", description="Remover banimento de um servidor")
    async def unban_server(self, interaction: discord.Interaction, server_id: str):
        if not self.is_manager(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)

        try:
            sid = int(server_id)
            async with aiohttp.ClientSession() as session:
                async with session.delete(f"{url_minha_api}/nino/servidor/desbanir/{sid}", headers={"Authorization": token_minha_api}) as response:
                    if response.status != 200:
                        return await interaction.response.send_message(f"Erro ao bani usuário dos sistemas do App ({response.status}).", ephemeral=True)
                    
            embed = discord.Embed(title="✅ Servidor Desbanido", description=f"**ID:** `{sid}`", color=discord.Color.green())
            await interaction.response.send_message(embed=embed)
        except ValueError:
            await interaction.response.send_message("❌ O ID fornecido não é um número válido.", ephemeral=True)
        except Exception as e:
            print(e)
            await interaction.response.send_message("❌ Erro ao desbanir servidor.", ephemeral=True)


    # ==============================================================================
    # MANUTENÇÃO E API
    # ==============================================================================
    @private_group.command(name="manutencao-anuncio", description="Anuncia manutenção e desliga o bot")
    async def announce_maintenance(self, interaction: discord.Interaction):
        if not self.is_manager(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)

        await interaction.response.send_message("📢 Iniciando protocolo de manutenção...", ephemeral=True)

        try:
            support_server = self.bot.get_guild(0)
            if support_server:
                status_channel = support_server.get_channel(0)
                if status_channel:
                    await status_channel.send('## <:status_dnd:0> MANUTENÇÃO CHEGANDO...\nMeus sistemas estão desligando. Até breve!')
            await self.bot.close()
        except Exception as e:
            print(f"Erro no desligamento: {e}")


    @private_group.command(name="add-penas", description="Adiciona penas via API")
    async def add_feathers(self, interaction: discord.Interaction, user: str, normal_feather: int = None, golden_feather: int = None, energy_feather: int = None):
        
        await interaction.response.defer(ephemeral=True)
        
        # Limpeza inteligente do pacote: só envia o que foi preenchido
        sending_data = {"uid": int(user)}
        if normal_feather is not None: sending_data["normal_feather"] = normal_feather
        if golden_feather is not None: sending_data["golden_feather"] = golden_feather
        if energy_feather is not None: sending_data["energy_feather"] = energy_feather

        cabecalhos = {"Authorization": token_minha_api} if token_minha_api else {}

        try:
            async with aiohttp.ClientSession() as session:
                async with session.patch(f"{url_minha_api}/nino/carteira/penas/add", headers=cabecalhos, json=sending_data) as response:
                    if response.status == 200:
                        dados = await response.json()
                        await interaction.followup.send(f"✅ Penas adicionadas!\n```json\n{dados}\n```")
                    else:
                        # CORREÇÃO CRÍTICA AQUI (await response.text())
                        erro_texto = await response.text()
                        await interaction.followup.send(f"❌ Erro API ({response.status}):\n```\n{erro_texto}\n```")
        except aiohttp.ClientError:
            await interaction.followup.send("❌ Não consegui ligar-me à API (Offline).")


    @private_group.command(name="set-penas", description="Define penas exatas via API")
    async def set_feathers(self, interaction: discord.Interaction, user: str, normal_feather: int = None, golden_feather: int = None, energy_feather: int = None):
        
        await interaction.response.defer(ephemeral=True)
        
        sending_data = {"uid": int(user)}
        if normal_feather is not None: sending_data["normal_feather"] = normal_feather
        if golden_feather is not None: sending_data["golden_feather"] = golden_feather
        if energy_feather is not None: sending_data["energy_feather"] = energy_feather

        cabecalhos = {"Authorization": token_minha_api} if token_minha_api else {}

        try:
            async with aiohttp.ClientSession() as session:
                async with session.patch(f"{url_minha_api}/nino/carteira/penas/set", headers=cabecalhos, json=sending_data) as response:
                    if response.status == 200:
                        resposta_api = await response.json() 
                        await interaction.followup.send(f"✅ Penas atualizadas com sucesso!\n```json\n{resposta_api}\n```")
                    else:
                        # CORREÇÃO CRÍTICA AQUI (await response.text())
                        erro_texto = await response.text()
                        await interaction.followup.send(f"❌ Erro API ({response.status}):\n```\n{erro_texto}\n```")
        except aiohttp.ClientError:
            await interaction.followup.send("❌ Não consegui ligar-me à API (Offline).")


    @private_group.command(name="add-emblema", description="Adiciona um Emblema a um usuário")
    async def add_emblem(self, interaction: discord.Interaction, user: str, emblem: str):
        
        await interaction.response.defer(ephemeral=True)
        
        sending_data = {"uid": int(user), "emblem": emblem.strip()}
        cabecalhos = {"Authorization": token_minha_api} if token_minha_api else {}

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(f"{url_minha_api}/nino/perfil/emblema/add", headers=cabecalhos, json=sending_data) as response:
                    if response.status == 200:
                        resposta_api = await response.json() 
                        await interaction.followup.send(f"✅ Emblema adicionado com sucesso!\n```json\n{resposta_api}\n```")
                    else:
                        # CORREÇÃO CRÍTICA AQUI (await response.text())
                        erro_texto = await response.text()
                        await interaction.followup.send(f"❌ Erro API ({response.status}):\n```\n{erro_texto}\n```")
        except aiohttp.ClientError:
            await interaction.followup.send("❌ Não consegui ligar-me à API (Offline).")


    @private_group.command(name="delete-emblema", description="Deleta um emblema de um usuário")
    async def delete_emblem(self, interaction: discord.Interaction, user: str, emblem: str):
        
        await interaction.response.defer(ephemeral=True)
        
        sending_data = {"uid": int(user), "emblem": emblem.strip()}
        cabecalhos = {"Authorization": token_minha_api} if token_minha_api else {}

        try:
            async with aiohttp.ClientSession() as session:
                async with session.delete(f"{url_minha_api}/nino/perfil/emblema/delete", headers=cabecalhos, json=sending_data) as response:
                    if response.status == 200:
                        resposta_api = await response.json() 
                        await interaction.followup.send(f"✅ Emblema removido com sucesso!\n```json\n{resposta_api}\n```")
                    else:
                        # CORREÇÃO CRÍTICA AQUI (await response.text())
                        erro_texto = await response.text()
                        await interaction.followup.send(f"❌ Erro API ({response.status}):\n```\n{erro_texto}\n```")
        except aiohttp.ClientError:
            await interaction.followup.send("❌ Não consegui ligar-me à API (Offline).")

    @commands.Cog.listener()
    async def on_ready(self):
        print("[ADMINISTRAÇÃO] Comandos PRIVADOS carregados com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(PrivatedCommands(bot))