import asyncio

import discord
from discord.ext import commands
from lib.functions import FuncsUtillities

from commands.ai_processes.AiManager import AiManager, AIResponseView

class NinoAISER(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot or message.is_system():
            return
            
        manager = AiManager(self.bot)

        # Verifica Banimento de Usuário e Servidor
        ban_embed = await manager.verify_bans(message.author.id, message.guild.id)
        if ban_embed:
            return await message.reply(embed=ban_embed)

        # Gatilhos
        cargo_bot_mencionado = any(role in message.guild.me.roles for role in message.role_mentions)
        respondendo_ao_bot = message.reference and isinstance(message.reference.resolved, discord.Message) and message.reference.resolved.author == self.bot.user
                
        if not (cargo_bot_mencionado or respondendo_ao_bot):
            return

        # Verifica Canais Permitidos
        canais_permitidos = await FuncsUtillities.taking_channel_permission_for_ai(server_id=message.guild.id)
        if not canais_permitidos or message.channel.id not in canais_permitidos:
            return

        # Verifica Energia
        energy_view = await manager.verify_energy(message.author)
        if energy_view:
            return await message.reply(view=energy_view)

        # Processamento da IA
        async with message.channel.typing():
            try:
                mensagens_brutas = [msg async for msg in message.channel.history(limit=10)]
                
                (mensagens, fontes, think, acoes, arquivos) = await manager.generate_response(
                    channel=message.channel,
                    user=message.author,
                    raw_messages=mensagens_brutas,
                    local_context="servidor"
                )

                for i, pedaco in enumerate(mensagens):
                    fontes_tela = fontes if i == len(mensagens) - 1 else None
                    # Aqui passamos o message.guild para ativar o botão de Salvar na DM!
                    view_final = AIResponseView(response_text=pedaco, sources=fontes_tela, server_context=message.guild)
                    await message.reply(view=view_final, silent=True, allowed_mentions=discord.AllowedMentions(everyone=False, roles=False))
                
                asyncio.create_task(manager.consume_energy(message.author.id))
                
            except Exception as e:
                print(f"Erro na IA do Servidor: {e}")
                await message.reply("Desculpe, tive um curto-circuito ao tentar pensar...\n-# Use `/nino feedback` se o erro persistir.")

    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Módulo de IA em Servidores carregado com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(NinoAISER(bot))