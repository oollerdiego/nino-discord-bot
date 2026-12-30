import os


import discord
from discord.ext import commands
import aiohttp
from dotenv import load_dotenv


load_dotenv()
url_minha_api = os.getenv("MINHA_API_URL")
token_minha_api = os.getenv("MINHA_API_TOKEN")

class Maintence(commands.Cog):
    """Classe responsável por rotinas de manutenção e limpeza automática do banco de dados."""
    def __init__(self, bot: commands.Bot):
        super().__init__()
        self.bot = bot

    # ==============================================================================
    # CANAIS NORMAIS APAGADOS
    # ==============================================================================
    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        """Dispara quando um canal de texto/voz é apagado no servidor."""
        async with aiohttp.ClientSession() as session:
            try:
                # Bate na NOVA ROTA passando o SID e o CID
                url_delete = f"{url_minha_api}/nino/servidor/canais-permitidos-ia/{channel.guild.id}/{channel.id}"
                
                async with session.delete(url_delete, headers={"Authorization": token_minha_api}) as response:
                    if response.status == 200:
                        print(f"[DB CLEANUP] Canal apagado e limpo da DB: {channel.name} ({channel.id})")
            except Exception as e:
                print(f"[DB CLEANUP ERROR] Falha ao tentar limpar o canal {channel.id}: {e}")

    # ==============================================================================
    # TÓPICOS (THREADS) APAGADOS
    # ==============================================================================
    @commands.Cog.listener()
    async def on_raw_thread_delete(self, payload: discord.RawThreadDeleteEvent):
        """Dispara quando um tópico é deletado, garantindo a captura fora do cache."""
        async with aiohttp.ClientSession() as session:
            try:
                # Bate na NOVA ROTA passando os IDs extraídos do payload
                url_delete = f"{url_minha_api}/nino/servidor/canais-permitidos-ia/{payload.guild_id}/{payload.thread_id}"
                
                async with session.delete(url_delete, headers={"Authorization": token_minha_api}) as response:
                    if response.status == 200:
                        print(f"[DB CLEANUP] Tópico limpo da DB: ({payload.thread_id})")
            except Exception as e:
                print(f"[DB CLEANUP ERROR] Falha ao tentar limpar o tópico {payload.thread_id}: {e}")

    # ==============================================================================
    # BOT EXPULSO OU SERVIDOR APAGADO
    # ==============================================================================
    @commands.Cog.listener()
    async def on_guild_remove(self, guild: discord.Guild):
        """Dispara quando o bot sai de um servidor (expulso ou servidor deletado)."""
        async with aiohttp.ClientSession() as session:
            try:
                # Bate na ROTA EXISTENTE que você já tinha no servers.py, que limpa tudo do servidor
                url_delete = f"{url_minha_api}/nino/servidor/canais-permitidos-ia/{guild.id}"
                
                async with session.delete(url_delete, headers={"Authorization": token_minha_api}) as response:
                    if response.status == 200:
                        print(f"[DB CLEANUP] Nino saiu do servidor '{guild.name}'. Todos os registros de IA apagados.")
            except Exception as e:
                print(f"[DB CLEANUP ERROR] Falha ao limpar registros do servidor {guild.id}: {e}")

async def setup(bot: commands.Bot):
    await bot.add_cog(Maintence(bot))