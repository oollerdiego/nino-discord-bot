import os
import io
import base64

import discord
import mercadopago
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv


# ====================================================================
# CONFIGURAÇÕES E VARIÁVEIS (Mercado Pago)
# ====================================================================
load_dotenv()
chave_mercado_pago = os.getenv("MERCADO_PAGO_API")

if chave_mercado_pago:
    sdk = mercadopago.SDK(chave_mercado_pago)
else:
    sdk = None
    print("[AVISO] Chave do Mercado Pago (MERCADO_PAGO_API) não encontrada no arquivo .env!")

# ====================================================================
# COMANDOS
# ====================================================================
class PurchasesNino(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    store_group = app_commands.Group(name="loja", description="Use esse comando para apoiar o Nino de forma ativa!")

    @store_group.command(name="doar", description="Faça uma doação para o projeto com o valor que desejar.")
    @app_commands.describe(
        valor="O valor em reais (R$) que você deseja doar. Ex: 5,50",
        nome="Seu nome para o recibo (Opcional)",
        email="Seu e-mail para receber o comprovante (Opcional)"
    )
    async def donate(self, interaction: discord.Interaction, valor: float, nome: str = None, email: str = None):
        await interaction.response.defer(ephemeral=True)
        
        if valor < 1.0:
            await interaction.followup.send("O valor mínimo para doação é R$ 1,00. Agradecemos muito a intenção!", ephemeral=True)
            return

        # Define quem é o pagador com base no que o usuário digitou (ou usa o padrão)
        email_pagador = email if email else "doador_anonimo_nino@nino.com"
        nome_pagador = nome if nome else interaction.user.name

        try:
            payment_data = {
                "transaction_amount": valor,
                "description": "Doação voluntária para o projeto Nino",
                "payment_method_id": "pix",
                "payer": {
                    "email": email_pagador,
                    "first_name": nome_pagador
                }
            }

            payment_response = sdk.payment().create(payment_data)
            payment = payment_response["response"]

            if "point_of_interaction" not in payment:
                await interaction.followup.send("Ops! Tivemos um problema ao gerar o Pix com o Mercado Pago.", ephemeral=True)
                return

            transaction_data = payment["point_of_interaction"]["transaction_data"]
            qr_code_base64 = transaction_data["qr_code_base64"]
            pix_copia_e_cola = transaction_data["qr_code"]

            image_data = base64.b64decode(qr_code_base64)
            arquivo_qr = discord.File(fp=io.BytesIO(image_data), filename="qrcode.png")

            embed = discord.Embed(
                title="<:golden_feather_coin_icon:0> Apoie o Projeto",
                description=(f"Olá, {interaction.user.mention}! Muito obrigado por tomar a iniciativa de apoiar o projeto.\n\n"
                             f"**Valor escolhido:** R$ {valor:.2f}\n\n"
                             "⚠️ **Atenção:** *Esta é uma doação voluntária. No momento, você não recebe nenhum benefício, funcionalidade extra ou produto em troca. Você está doando pelo simples desejo de apoiar!*"),
                color=discord.Color.gold()
            )
            embed.add_field(name="Pix Copia e Cola", value=f"```{pix_copia_e_cola}```", inline=False)
            embed.set_image(url="attachment://qrcode.png")
            
            await interaction.followup.send(embed=embed, file=arquivo_qr, ephemeral=True)
            
        except Exception as e:
            print(f"Erro ao gerar Pix: {e}")
            await interaction.followup.send("Ops! Ocorreu um erro interno ao gerar sua doação.", ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(PurchasesNino(bot))