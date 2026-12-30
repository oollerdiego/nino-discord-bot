# ====================================================================
# Bibliotecas Nativas
# ====================================================================
import os
import datetime

# ====================================================================
# Bibliotecas de Terceiros (PIP)
# ====================================================================
import aiohttp
import discord
from discord.ext import commands, tasks
from dotenv import load_dotenv
from ollama import AsyncClient

# ====================================================================
# CONFIGURAÇÕES GERAIS E VARIÁVEIS
# ====================================================================
load_dotenv()
hf_url = os.getenv("URL_DO_HF")
hf_token = os.getenv("MEU_TOKEN_DO_HF")
token_minha_api = os.getenv("MINHA_API_TOKEN")
url_minha_api = os.getenv("MINHA_API_URL")


# Configuração estática e limpa do Fuso Horário (Brasília UTC-3)
FUSO_HORARIO = datetime.timezone(datetime.timedelta(hours=-3))
HORA_RESET = datetime.time(hour=0, minute=00, tzinfo=FUSO_HORARIO)


class TasksDeVerificacao(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Inicia o loop na construção da classe (mais seguro que no on_ready)
        self.check_set_reset_and_refil_stuff.start()

    # ==============================================================================
    # SUB-TAREFAS INDEPENDENTES
    # ==============================================================================
    async def _reset_energy_feathers(self) -> str:
        """Reseta as penas de energia e devolve o status"""
        if not token_minha_api:
            return "API Token ausente no .env"

        headers = {"Authorization": token_minha_api}

        sending_data = {"uid": 0, "energy_feather": 20}
        try:
            async with aiohttp.ClientSession() as session:
                async with session.patch(url=f"{url_minha_api}/nino/carteira/penas/set", headers=headers, json=sending_data) as response:
                    if response.status == 200:
                        return "Sucesso"
                    else:
                        return f"Erro API: {response.status}"
        except aiohttp.ClientError:
            return "Erro de rede (API Offline)"


    async def _reset_prestiges(self) -> str:
        """Zera os contadores de prestígio e devolve o status"""
        async with aiohttp.ClientSession() as session:
            async with session.patch(f"{url_minha_api}/nino/perfil/reset-deu-prestigios", headers={"Authorization": token_minha_api}) as response:
                if response.status != 200:
                    return f"Erro no reset de Gave Prestige ({response.status})"
                
                return "Sucesso"


    async def _update_ai_status(self) -> str:
        """Gera e atualiza o status via IA e devolve o status"""
        if not hf_url or not hf_token:
            return "Credenciais do HuggingFace ausentes"
            
        try:
            cliente_seguro = AsyncClient(host=hf_url, headers={'Authorization': f'Bearer {hf_token}'})
            await cliente_seguro.pull(model='llama3.2')
            
            res = await cliente_seguro.chat(
                model='llama3.2', 
                messages=[{'role': 'user', 'content': "Você cria uma pergunta baseada em alguma notícia antiga, bem curta, com até 15 palavras. Não dê a resposta, apenas atice a curiosidade do usuário!"}]
            )
            new_status = res['message']['content']
            
            activity = discord.CustomActivity(name=new_status, emoji=":wumpus_holding_heart:")
            await self.bot.change_presence(activity=activity, status=discord.Status.online)
            return "Sucesso"
            
        except Exception as e:
            return f"Erro IA: {e}"


    # ==============================================================================
    # O LOOP PRINCIPAL DA MEIA NOITE
    # ==============================================================================
    @tasks.loop(time=HORA_RESET)
    async def check_set_reset_and_refil_stuff(self):
        
        # Executa as 3 tarefas de forma independente. Se uma falhar, não afeta a outra!
        res_penas = await self._reset_energy_feathers()
        res_prest = await self._reset_prestiges()
        res_ia = await self._update_ai_status()

        # Monta o relatório dinâmico
        mensagem = (
            f"**🕛 Relatório da Meia Noite executado!**\n"
            f"> <:energy_feather_coin_icon:0> **Penas de Energia:** `{res_penas}`\n"
            f"> <:prestige_icon:0> **Prestígios:** `{res_prest}`\n"
            f"> <:SparkleGeminiIcon:0> **Status da IA:** `{res_ia}`"
        )

        # Envio seguro do relatório
        support_server = self.bot.get_guild(0)
        if support_server:
            feedback_channel = support_server.get_channel(0)
            if feedback_channel:
                await feedback_channel.send(content=mensagem)


    @check_set_reset_and_refil_stuff.before_loop
    async def before_check(self):
        """Impede que o loop tente rodar antes de o bot estar 100% online"""
        await self.bot.wait_until_ready()


    def cog_unload(self):
        """Desliga o loop caso esse arquivo precise ser recarregado (/sistema_reload)"""
        self.check_set_reset_and_refil_stuff.cancel()


    @commands.Cog.listener()
    async def on_ready(self):
        print("[LOOPS] Rotinas automáticas engatilhadas com sucesso.")


async def setup(bot: commands.Bot):
    await bot.add_cog(TasksDeVerificacao(bot))