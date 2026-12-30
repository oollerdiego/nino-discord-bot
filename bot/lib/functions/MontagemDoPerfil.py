import os
from datetime import datetime

import discord
import aiohttp
from discord.ext import commands
from dotenv import load_dotenv

from lib.functions import FuncsUtillities


token_minha_api = os.getenv("MINHA_API_TOKEN")
url_minha_api = os.getenv("MINHA_API_URL")


class UserProfile(discord.ui.LayoutView):
    """Classe construtora representante do Perfil do Usuário"""
    
    def __init__(self, user: discord.User, user_data: tuple, user_trigger: discord.User, bot: commands.Bot):
        super().__init__()
        self.user = user
        self.user_data = user_data
        self.user_trigger = user_trigger
        self.bot = bot

        # Desempacotando as informações da Tupla para facilitar a leitura no código
        _, sobre_mim, url_banner, cor_hex, xp, prestigios = self.user_data

        # Verificação inteligente de Banner (Ignora parâmetros de link como ?size=1024)
        banner_valido = url_banner if url_banner and str(url_banner).split("?")[0].lower().endswith((".gif", ".png", ".jpeg", ".jpg")) else "https://www.gifcen.com/wp-content/uploads/2022/07/discord-banner-gif-5.gif"

        # Ferramenta nativa do Discord para escapar caracteres especiais (substitui o seu .replace)
        nome_escapado = discord.utils.escape_markdown(self.user.name)

        container1 = discord.ui.Container(
            discord.ui.Section(
                discord.ui.TextDisplay(content=f"## {self.user.mention}"),
                discord.ui.TextDisplay(content=f"-# @{nome_escapado} • {self.user.id}"),
                
                # Cálculo de nível seguro
                discord.ui.TextDisplay(content=f"**## <:xp_icon:0> Nível: {max(1, xp // 1000)}     <:prestige_icon:0> Prestígios: {prestigios}**"),
                
                accessory=discord.ui.Thumbnail(
                    media=self.user.display_avatar.url,
                    description="Avatar de usuário"
                ),
            ),

            discord.ui.ActionRow(
                discord.ui.Button(label="Emblemas", style=discord.ButtonStyle.gray, emoji="<:emblem_icon:0>", id=1), 
                discord.ui.Button(label="Prestigiar" if self.user_trigger != self.user else "Ver Prestígios", style=discord.ButtonStyle.gray, emoji="<:prestige_icon:0>", id=2)
            ),

            discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small),
            discord.ui.TextDisplay(content="### <:infos_icon:0> Sobre mim:"),
            discord.ui.TextDisplay(content=sobre_mim),
            
            discord.ui.MediaGallery(discord.MediaGalleryItem(media=banner_valido, description="Banner do Usuário")),
            accent_colour=discord.Colour.from_str(cor_hex)
        )
        
        self.add_item(container1)

        # Botão de edição apenas para o dono do perfil
        if self.user == self.user_trigger:
            container1.add_item(discord.ui.ActionRow(discord.ui.Button(label="Editar perfil", style=discord.ButtonStyle.blurple, emoji="✍️", id=3)))
        
        # Conectando os botões às funções
        self.find_item(1).callback = self.emblems_button
        self.find_item(2).callback = self.prestige_button
        
        edit_btn = self.find_item(3)
        if edit_btn:
            edit_btn.callback = self.edit_profile


    async def emblems_button(self, interaction: discord.Interaction):
        # return await interaction.response.send_message("Essta funcionalidade está em manutenção.", ephemeral=True)
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{url_minha_api}/nino/perfil/emblemas/{self.user.id}", headers={"Authorization": token_minha_api}) as response:
                if response.status != 200:
                    return await interaction.response.send_message(f"Opa, houve um erro ao tentar recuperar os emblemas ({response.status}). Se persistir, contate o suporte.", ephemeral=True)
                
                data: dict = await response.json()

                badges: list[dict] = data.get("badges")

                text_badges_concatenation = ""

                for badge_obj in badges:
                    text_badges_concatenation += f"# {badge_obj["badge"]}\n-# {datetime.strptime(badge_obj["gain_date"][:-9], "%Y-%m-%d").strftime("%d/%m/%Y")}\n"
                
                embed = discord.Embed(
                    title="Emblemas de Usuário",
                    description=text_badges_concatenation,
                    color=discord.Colour.random()
                )

                await interaction.response.send_message(embed=embed, ephemeral=True)
        

    async def prestige_button(self, interaction: discord.Interaction):
        # return await interaction.response.send_message("Essta funcionalidade está em manutenção.", ephemeral=True)
        if self.user.id == interaction.user.id:
            url_prestigios = f"{url_minha_api}/nino/perfil/prestigios-como-receptor/{interaction.user.id}"
            async with aiohttp.ClientSession() as session:
                async with session.get(url=url_prestigios, headers={"Authorization": token_minha_api}) as resp_prestigios:
                    if resp_prestigios.status != 200:
                        # Erro específico se o perfil carregar, mas os prestígios falharem
                        return await interaction.response.send_message(f"Opa, houve um problema ao tentar recuperar seus prestígios. ({resp_prestigios.status})", ephemeral=True)

                    embed = discord.Embed(
                        title="<:prestige_icon:0> Seus 8 prestígios mais recentes!",
                        description="### Quem enviou — Mensagem — Quando recebeu",
                        color=discord.Colour.blue(),
                    )
                    # embed.set_footer(text="Os 8 prestígios mais recentes aparecem aqui!")

                    data: dict = await resp_prestigios.json()
                    prestiges_list: list = data.get("prestiges")[:10]
                    prestiges_list_str = ""
                    for prestige in prestiges_list:
                        user_sender: discord.User = await self.bot.fetch_user(prestige[0])
                        prestige_message: str = prestige[1]
                        prestige_date: str = prestige[2]
                        prestige_date = prestige_date[:10]
                        prestige_date = datetime.strptime(prestige_date, "%Y-%m-%d").strftime("%d/%m/%Y")
                        prestiges_list_str += f"{user_sender.mention} - {prestige_message}\n{prestige_date}\n\n"
                    
                    embed.description += f"\n\n{prestiges_list_str}"
                    return await interaction.response.send_message(embed=embed, ephemeral=True)
        
        async with aiohttp.ClientSession() as session:
            sending_data = {"uid": interaction.user.id}
            async with session.post(url=f"{url_minha_api}/nino/perfil/obter", headers={"Authorization": token_minha_api}, json=sending_data) as response:
                if response.status != 200:
                    return await interaction.response.send_message(f"Opa, tivemos um problema ao verificar os prestígios ({response.status}). Se persistir, avise a equipe.", ephemeral=True)
                
                data: dict = await response.json()
                gave_prestige: int = data.get("gave_prestige")
        
        if gave_prestige == 1:
            embed = discord.Embed(
                title="Calma ai, parceiro!",
                description="Você já deu um prestígio hoje, só pode dar outro amanhã.",
                color=discord.Colour.random()
            )
            return await interaction.response.send_message(embed = embed, ephemeral=True)

        class ModalPrestigiar(discord.ui.Modal):
            def __init__(self, user: discord.User):
                super().__init__(title=f"Prestigiar {user.global_name}", timeout=None)
                self.user = user

            reason = discord.ui.Label(
                text="Por quê restigiar?",
                description="Escreva o porque do prestígio a essa pessoa!",
                component=discord.ui.TextInput(placeholder="Essa pessoa é maravilhosa!", style=discord.TextStyle.short, min_length=10, max_length=50)
            )
        
            async def on_submit(self, interaction: discord.Interaction):
                async with aiohttp.ClientSession() as session:
                    sending_data = {
                        "uid": interaction.user.id,
                        "uid_target": self.user.id,
                        "reason": self.reason.component.value
                    }
                    async with session.post(f"{url_minha_api}/nino/perfil/prestigiar", headers={"Authorization": token_minha_api}, json=sending_data) as response:
                        if response.status != 200:
                            return await interaction.response.send_message(f"Opa, houve um erro ao tentar recuperar os emblemas ({response.status}). Se persistir, contate o suporte.", ephemeral=True)
                        
                        embed = discord.Embed(
                            title=f"Você prestigiou {self.user.global_name}!",
                            description="Parabéns pela iniciativa!",
                            color=discord.Colour.random()
                        )

                        await interaction.response.send_message(embed=embed, ephemeral=True)
        
        await interaction.response.send_modal(ModalPrestigiar(user=self.user))

    async def edit_profile(self, interaction: discord.Interaction):
        if interaction.user != self.user:
            embed = discord.Embed(title="Não permitido.", description="Oloko, não é possível editar o perfil de outra pessoa...", color=discord.Colour.yellow())
            return await interaction.response.send_message(embed=embed, ephemeral=True)

        async with aiohttp.ClientSession() as session:
            sending_data = {"uid": self.user.id}
            async with session.post(f"{url_minha_api}/nino/perfil/obter", headers={"Authorization": token_minha_api}, json=sending_data) as response:
                if response.status != 200:
                    return await interaction.response.send_message(f"Opa, houve um erro ao tentar recuperar informações do perfil para edição ({response.status}). Se persistir, contate o suporte.")
                
                data: dict = await response.json()

                about_me_atual, banner_atual, cor_atual = (data.get("about_me"), data.get("banner_url"), data.get("profile_color"))

        # Criamos a classe Modal dentro da função para podermos passar as variáveis atuais nela
        class ProfileEditModal(discord.ui.Modal, title="Editando o Perfil"):
            about_me = discord.ui.TextInput(
                style=discord.TextStyle.paragraph, label="Defina um \"Sobre mim\"", placeholder="Esse é meu perfil, e ai!?", required=False, max_length=200
            )
            banner_url = discord.ui.TextInput(
                style=discord.TextStyle.short, label="Defina um \"Banner\"", placeholder="sua url .gif .png ou .jpg", required=False, max_length=1300
            )
            profile_color = discord.ui.TextInput(
                style=discord.TextStyle.short, label="Defina uma Cor em Hexadecimal!", placeholder="Ex: #FFE4B5 ou FFE4B5", required=False, max_length=7
            )

            def __init__(self, current_about, current_banner, current_color):
                super().__init__()
                # UX: Preenche os campos com as informações que o usuário já tinha antes de editar
                self.about_me.default = current_about
                self.banner_url.default = current_banner
                self.profile_color.default = current_color
                
                # Salvamos as informações antigas para caso ele deixe o campo em branco
                self.current_about = current_about
                self.current_banner = current_banner
                self.current_color = current_color
            
            async def on_submit(self, interaction: discord.Interaction):
                # Usamos .value para pegar a resposta. Se vier vazio, mantemos a antiga.
                final_about = self.about_me.value.strip() or self.current_about
                final_banner = self.banner_url.value.strip() or self.current_banner
                
                # Lógica simplificada da cor
                cor = self.profile_color.value.strip()
                final_color = ("#" + cor if cor and not cor.startswith("#") else cor) or self.current_color

                async with aiohttp.ClientSession() as session:
                    sending_data = {
                        "uid": 0,
                        "about_me": final_about,
                        "banner": final_banner,
                        "color": final_color
                    }
                    async with session.patch(f"{url_minha_api}/nino/perfil/atualizar", headers={"Authorization": token_minha_api}, json=sending_data) as response:
                        if response.status != 200:
                            return await interaction.response.send_message(f"Erro ao tentar atualizar seu perfil ({response.status}). Se persistir, contate o Suporte.", ephemeral=True)

                embed = discord.Embed(
                    title="Perfil editado com sucesso!",
                    description=f"## Sobre mim:\n{final_about}\n## Banner:\n",
                    color=discord.Colour.from_str(final_color),
                )
                if final_banner:
                    embed.set_image(url=final_banner)
                
                embed.set_footer(text="A cor \"#24ff00\" pode ser vista na barra lateral")
                await interaction.response.send_message(embed=embed, ephemeral=True)
            
        await interaction.response.send_modal(ProfileEditModal(about_me_atual, banner_atual, cor_atual))


    @classmethod
    async def user_profile_get_data(cls, user: discord.User, user_trigger: discord.User, bot: commands.Bot):
        
        # Cria os valores padrão iniciais caso as informações estejam vazias
        about_me = "Usuário misterioso... Nenhuma informação por aqui ainda."
        banner_url = None
        profile_color = "#5865F2"
        user_experience = 1000
        quantidade_prestigios = 0

        async with aiohttp.ClientSession() as session:
            
            # --- 1. REQUISIÇÃO DO PERFIL ---
            url_perfil = f"{url_minha_api}/nino/perfil/obter"
            dados_envio = {"uid": user.id}
            
            async with session.post(url=url_perfil, headers={"Authorization": token_minha_api}, json=dados_envio) as resp_perfil:
                if resp_perfil.status != 200:
                    # Erro específico se falhar ao buscar o perfil
                    msg_erro = f"Tivemos um erro ao recuperar o perfil... ({resp_perfil.status}). Informe a equipe."
                    user_data_erro = (user.id, msg_erro, None, "#E30000", 0, 0)
                    return cls(user=user, user_data=user_data_erro, user_trigger=user_trigger, bot=bot)
                
                dados_perfil: dict = await resp_perfil.json()
                
                # Atualiza as variáveis padrão com os dados que vieram do banco
                about_me = dados_perfil.get("about_me") or about_me
                banner_url = dados_perfil.get("banner_url")
                profile_color = dados_perfil.get("profile_color") or profile_color
                user_experience = dados_perfil.get("user_experience", user_experience)


            # --- 2. REQUISIÇÃO DOS PRESTÍGIOS COMO RECEPTOR ---
            url_prestigios = f"{url_minha_api}/nino/perfil/prestigios-como-receptor/{user.id}"
            
            async with session.get(url=url_prestigios, headers={"Authorization": token_minha_api}) as resp_prestigios:
                if resp_prestigios.status != 200:
                    # Erro específico se o perfil carregar, mas os prestígios falharem
                    msg_erro = f"Perfil carregado, mas erro ao buscar prestígios... ({resp_prestigios.status})."
                    user_data_erro = (user.id, msg_erro, banner_url, "#E30000", user_experience, 0)
                    return cls(user=user, user_data=user_data_erro, user_trigger=user_trigger, bot=bot)
                
                dados_prestigios: dict = await resp_prestigios.json()
                
                # Pega apenas a quantidade de prestígios que a sua API retorna
                quantidade_prestigios = dados_prestigios.get("quantity", 0)


        # --- 3. SUCESSO TOTAL ---
        # Se o código chegou até aqui, as duas requisições deram certo!
        user_data = (user.id, about_me, banner_url, profile_color, user_experience, quantidade_prestigios)
        
        return cls(user=user, user_data=user_data, user_trigger=user_trigger, bot=bot)