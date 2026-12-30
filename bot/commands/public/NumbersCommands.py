import re
from random import randint

import discord
from discord import app_commands
from discord.ext import commands


class RerollButton(discord.ui.View):
    def __init__(self, sides: int):
        super().__init__(timeout=180)
        self.sides = sides
    
    def _gerar_embed(self, user_mention: str) -> discord.Embed:
        chosen = randint(1, self.sides)
        return discord.Embed(
            description=f"## 🎲 DADO DE {self.sides} LADOS\n{user_mention} rolou um dado de {self.sides} lados!\n## Caiu em: {chosen}",
            color=discord.Colour.blue()
        )

    @discord.ui.button(label="Rolar novamente", style=discord.ButtonStyle.green, emoji="🎲")
    async def reroll_dice(self, interaction: discord.Interaction, button: discord.Button):
        novo_embed = self._gerar_embed(interaction.user.mention)
        # Envia como uma nova mensagem para não sobrepor o dado original
        await interaction.response.send_message(embed=novo_embed, view=self)


class NumbersCommands(commands.Cog): 
    """SESSÃO DESTINADA A COMANDOS QUE INTERAGEM COM NÚMEROS EM SUA ESSÊNCIA"""
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    nums_group = app_commands.Group(name="nums", description="Faça cálculos através desse comando!")

    @nums_group.command(name="calculadora", description="📐 | Faça os cálculos manualmente por aqui. Ex: 2*2 = 4")
    @app_commands.describe(expression="Forneça o cálculo. Ex: 2*2 para multiplicação ou 2^2 para potência")
    async def calculate(self, interaction: discord.Interaction, expression: str):
        await interaction.response.defer()
        
        if "√" in expression:
            return await interaction.followup.send(f"{interaction.user.mention} Eita! Ainda não suporto raiz quadrada no formato `√`. Peço desculpas pelo inconveniente.")

        # SEGURANÇA MÁXIMA: Filtra a entrada para permitir APENAS números e matemática
        if not re.match(r'^[0-9\+\-\*\/\^\.\(\)\s]+$', expression):
            return await interaction.followup.send("Expressão inválida: Por segurança, utilize apenas números e operadores matemáticos (+, -, *, /, ^).")

        try:
            safe_expression = expression.replace("^", "**")
            # Calcula bloqueando funções nativas perigosas do sistema
            result = eval(safe_expression, {"__builtins__": None}, {})
            await interaction.followup.send(f"### O resultado de ``{expression}`` é: ``{result}``")
        except Exception:
            await interaction.followup.send(f"Expressão matemática inválida. Verifique os termos em ``{expression}`` e tente novamente.")


    @nums_group.command(name='dado', description='🎲 | Rola um dado de 4 até 20 lados!')
    @app_commands.describe(sides='Escolhe a quantidade de lados')
    @app_commands.choices(sides=[
        discord.app_commands.Choice(name="4 LADOS", value=4),
        discord.app_commands.Choice(name='6 LADOS', value=6),
        discord.app_commands.Choice(name='10 LADOS', value=10),
        discord.app_commands.Choice(name='12 LADOS', value=12),
        discord.app_commands.Choice(name='20 LADOS', value=20),
    ])
    async def roll(self, interaction: discord.Interaction, sides: discord.app_commands.Choice[int]):
        await interaction.response.defer()

        view_dado = RerollButton(sides=sides.value)
        embed_inicial = view_dado._gerar_embed(interaction.user.mention)

        await interaction.followup.send(embed=embed_inicial, view=view_dado)


    @nums_group.command(name='numero_aleatorio', description='🎱 | Gera um numero aleatório')
    @app_commands.describe(minimum='Selecione o número mínimo')
    @app_commands.describe(maximum='Selecione o número limite')
    async def getrandom_number(self, interaction: discord.Interaction, minimum: int, maximum: int):
        await interaction.response.defer()

        # Limite máximo inteligente
        maximum = min(maximum, 100000000)

        # Prevenção de quebra lógica: inverte se o usuário colocar mínimo maior que máximo
        if minimum > maximum:
            minimum, maximum = maximum, minimum

        number = randint(minimum, maximum)

        embed = discord.Embed(
            title=f'{interaction.user.display_name} SORTEOU UM NÚMERO ENTRE ({minimum} E {maximum})',
            color=0x86ecf4,
        )
        embed.add_field(name='O VALOR ESCOLHIDO FOI:', value=f'**{number}**\n.')
        
        await interaction.followup.send(embed=embed)


    @nums_group.command(name='quais_as_chances', description='🎰 | Quais as chances de algo ocorrer?')
    @app_commands.describe(fact='O que pode acontecer?')
    async def percentage(self, interaction: discord.Interaction, fact: str):
        await interaction.response.defer()

        percentage = randint(0, 100)

        if percentage <= 25:
            footer_text = "É relativamente baixo, mas não sou vidente."
        elif percentage <= 50:
            footer_text = "É relevante, mas não sou vidente."
        elif percentage <= 75:
            footer_text = "É um valor até que alto, mas não sou vidente."
        elif percentage <= 99:
            footer_text = "É quase uma certeira, mas não sou vidente."
        else:
            footer_text = "Seria garantido, mas não sou vidente."

        embed = discord.Embed(
            title="SERÁ QUE TEM CHANCE DISSO ACONTECER?",
            description=f"## '{fact.upper()}'\n# **{percentage}%**\n-# Os números são fictícios e sem embasamento ;)",
            color=discord.Color.random(),
        )
        embed.set_footer(text=footer_text)

        await interaction.followup.send(embed=embed)


    @commands.Cog.listener()
    async def on_ready(self):
        print("[SERVERS] Comandos de NÚMEROS carregados com sucesso!")

async def setup(bot: commands.Bot):
    await bot.add_cog(NumbersCommands(bot))