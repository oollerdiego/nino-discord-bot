import asyncio

import discord
from discord.ext import commands

# Importações limpas puxando tudo do Manager
from commands.ai_processes.AiManager import AiManager, AIResponseView

class NinoAIDM(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author == self.bot.user or message.is_system() or not isinstance(message.channel, discord.DMChannel):
            return
        
        # 1. Instancia o Cérebro
        manager = AiManager(self.bot)
        
        # 2. Verifica Banimento automaticamente
        ban_embed = await manager.verify_bans(message.author.id)
        if ban_embed:
            return await message.reply(embed=ban_embed)

        # 3. Verifica Energia automaticamente
        energy_view = await manager.verify_energy(message.author)
        if energy_view:
            return await message.reply(view=energy_view)

        # 4. Inicia a Inteligência
        async with message.channel.typing():
            try:
                mensagens_brutas = [msg async for msg in message.channel.history(limit=20)]
                
                # Chamada limpa (sem precisar passar instrucoes_sistema)
                (mensagens, fontes, think, acoes, arquivos) = await manager.generate_response(
                    channel=message.channel,
                    user=message.author,
                    raw_messages=mensagens_brutas,
                    local_context="dm"
                )

                for i, pedaco in enumerate(mensagens):
                    fontes_tela = fontes if i == len(mensagens) - 1 else None
                    await message.reply(view=AIResponseView(response_text=pedaco, sources=fontes_tela), silent=True)

                # Desconta energia em segundo plano
                asyncio.create_task(manager.consume_energy(message.author.id))

            except Exception as e:
                print(f"Erro na IA (DM): {e}")
                await message.reply("Desculpe, tive um curto-circuito...\n-# Use `/nino feedback` se o erro persistir.")

async def setup(bot: commands.Bot):
    await bot.add_cog(NinoAIDM(bot))