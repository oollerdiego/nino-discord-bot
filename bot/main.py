import discord
import asyncio
import os
import logging
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv
import aiohttp

from lib.functions.OnCommandsValidations import FuncsValidations

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# -> DOTENV
load_dotenv()
app_key = os.getenv("APP_KEY")
url_minha_api = os.getenv("MINHA_API_URL")
token_minha_api = os.getenv("MINHA_API_TOKEN")

# ====================================================================
# A CLASSE DO BOT (Programação Orientada a Objetos)
# ====================================================================
class NinoBot(commands.Bot):
    def __init__(self):
        # Configura as intenções (Permissões de leitura do bot)
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True

        super().__init__(
            command_prefix='N!',
            intents=intents,
            help_command=None
        )

    # SETUP HOOK: A Sala de Preparação
    async def setup_hook(self):
        print("-------> Inicializando os sistemas do App...")
        
        # Conecta o Porteiro e a Central de Erros puxando do nosso ficheiro isolado
        self.tree.interaction_check = FuncsValidations.check_bans
        self.tree.on_error = FuncsValidations.central_de_erros

        # Carregador Automático de Comandos (Cogs)
        for item in os.listdir("commands"):
            if item.startswith("__") or item.endswith("__"):
                continue

            path_completo = os.path.join("commands", item)

            if os.path.isdir(path_completo):
                for file in os.listdir(path_completo):
                    if file.endswith(".py") and not file.startswith("__"):
                        try:
                            await self.load_extension(f'commands.{item}.{file[:-3]}')
                            print(f"✅ Carregado: commands.{item}.{file[:-3]}")
                        except Exception as e:
                            print(f"❌ Erro em {file}: {e}")

            elif item.endswith(".py"):
                try:
                    await self.load_extension(f'commands.{item[:-3]}')
                    print(f"✅ Carregado: commands.{item[:-3]}")
                except Exception as e:
                    print(f"❌ Erro em {item}: {e}")

    # ON READY: Quando o bot finalmente entra no Discord
    async def on_ready(self):
        activity = discord.CustomActivity(name='Seu assistente no Discord!', emoji=":wumpus_holding_heart:")
        await self.change_presence(status=discord.Status.online, activity=activity)
        
        print('='*25)
        print(f'O {self.user.name} está online e pronto!')
        print('='*25)

        # Sincronização dos comandos Globais
        await self.tree.sync(guild=None)
        
        # Sincronização Local (FORÇADA)
        # O discord.Object ignora o cache e obriga a sincronização a acontecer
        support_guild_obj = discord.Object(id=0)
        await self.tree.sync(guild=support_guild_obj)
        print("✅ Comandos do servidor de suporte sincronizados!")

    # ON APP COMMAND COMPLETION: O Pós-Comando
    async def on_app_command_completion(self, interaction: discord.Interaction, command: app_commands.AppCommand):
        categorias_monitoradas = ["CategoriesCommands", "ChannelsCommands", "EmbedsCommands", "MembersCommands", "MessagesCommands", "RolesCommands"]
        comandos_especificos = []
        
        cog_name = command.binding.__class__.__name__ if command.binding else None
        
        if cog_name in categorias_monitoradas or command.name in comandos_especificos:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{url_minha_api}/nino/servidor/canal-registros/{interaction.guild.id}", headers={"Authorization": token_minha_api}) as response:
                    if response.status != 200:
                        return print(f"Erro ao buscar canal de registros ({response.status})")
                    
                    data: dict = await response.json()
                    channel_id = data.get("cid")

            if channel_id:
                channel = self.get_channel(channel_id) or await self.fetch_channel(channel_id)
                if channel:
                    embed_recebida = interaction.extras.get("to_log_embed")

                    if embed_recebida:
                        embed_final = embed_recebida
                        embed_final.title = f"LOG: {embed_final.title}"
                        embed_final.description = f"**Quem fez:** {interaction.user.mention} (`{interaction.user.id}`)\n\n{embed_final.description}"
                        embed_final.color = discord.Colour.yellow()
                    else:
                        embed_final = discord.Embed(
                            title=f"Comando /{command.qualified_name} usado!",
                            description=f"O usuário {interaction.user.mention} ({interaction.user.id}) usou o comando.",
                            color=discord.Colour.red()
                        )
                    await channel.send(content="### <:status_idle:0> Envio de Registro", embed=embed_final)
        
        # async with aiosqlite.connect("lib/db/user_configurations.db") as db:
        #     return print("Essta funcionalidade está em manutenção.")

        #     targets = [interaction.user.id, self.user.id]
        #     for idt in targets:
        #         await db.execute("INSERT INTO commands_use_register (user_id, qtd_used_commands) VALUES (?, 1) ON CONFLICT (user_id) DO UPDATE SET qtd_used_commands = qtd_used_commands + 1", (idt,))
        #     await db.execute("UPDATE user_profile SET user_experience = user_experience + 10 WHERE user_id = ?", (interaction.user.id,))
        #     await db.commit()

# ====================================================================
# INICIALIZAÇÃO DO SCRIPT
# ====================================================================
async def main():
    bot = NinoBot()
    try:
        await bot.start(app_key)
    except Exception as e:
        print(f"Erro Fatal ao iniciar o bot: {e}")

if __name__ == "__main__":
    asyncio.run(main())