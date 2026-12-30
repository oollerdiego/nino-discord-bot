import os
import re
import inspect
from datetime import datetime
import discord
import aiohttp
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from ollama import AsyncClient
from lib.functions import FuncsUtillities, FuncsErrorTreatments

load_dotenv()

# ==============================================================================
# UI COMPONENTS (User Interface)
# ==============================================================================
class AIResponseView(discord.ui.LayoutView):
    def __init__(self, response_text: str, sources: list = None, server_context: discord.Guild = None):
        super().__init__(timeout=None)
        self.original_response = response_text
        self.sources_list = sources
        self.server_context = server_context

        # Dictionary to convert LaTeX to Discord Unicode
        latex_to_convert = {
            "$\\div$": "÷", "$\\times$": "×", "$\\infty$": "∞", "$\\pi$": "π", "$\\sqrt$": "√",
            "$\\leftarrow$": "←", "$\\rightarrow$": "→", "$\\leftrightarrow$": "↔",
            "$\\Leftarrow$": "⇐", "$\\Rightarrow$": "⇒", "$\\Leftrightarrow$": "⇔",
            "$\\longleftarrow$": "⟵", "$\\longrightarrow$": "⟶", "$\\longleftrightarrow$": "⟷",
            "$\\Longleftarrow$": "⟸", "$\\Longrightarrow$": "⟹", "$\\Longleftrightarrow$": "⟺",
            "$\\uparrow$": "↑", "$\\downarrow$": "↓", "$\\updownarrow$": "↕",
            "$\\Uparrow$": "⇑", "$\\Downarrow$": "⇓", "$\\Updownarrow$": "⇕",
            "$\\leftleftarrows$": "⇇", "$\\rightleftarrows$": "⇄", "$\\circlearrowleft$": "↺",
            "$\\circlearrowright$": "↻", "$\\curvearrowleft$": "↶", "$\\curvearrowright$": "↷"
        }

        # Optimized Regex Processing
        search_pattern = "|".join(map(re.escape, latex_to_convert.keys()))
        response_text = re.sub(search_pattern, lambda m: latex_to_convert[m.group(0)], response_text)

        # Cleanup residual LaTeX formatting
        response_text = response_text.replace("\\[", "").replace("\\]", "").replace("\\(", "").replace("\\)", "")
        response_text = re.sub(r'\\text\{([^}]+)\}', r'\1', response_text)
        response_text = re.sub(r'\\mathbf\{([^}]+)\}', r'**\1**', response_text)
        response_text = re.sub(r'\\textbf\{([^}]+)\}', r'**\1**', response_text)
        response_text = re.sub(r'\\mathit\{([^}]+)\}', r'*\1*', response_text)
        response_text = re.sub(r'\\textit\{([^}]+)\}', r'*\1*', response_text)
        response_text = re.sub(r'\\underline\{([^}]+)\}', r'__\1__', response_text)
        response_text = re.sub(r'\\frac\{([^}]+)\}\{([^}]+)\}', r'\1/\2', response_text)
        response_text = re.sub(r'\\sout\{([^}]+)\}', r'~~\1~~', response_text)
        response_text = re.sub(r'\\st\{([^}]+)\}', r'~~\1~~', response_text)

        # Visual splitting by "---"
        response_text = response_text.replace("####", "###")
        response_parts = response_text.split("---")
        
        for i, part in enumerate(response_parts):
            if part.strip():
                self.add_item(discord.ui.TextDisplay(content=part.strip()))
            if i < len(response_parts) - 1 and any(p.strip() for p in response_parts[i+1:]):
                self.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.large))

        # Safe Addition of Sources Menu
        if sources:
            unique_sources = list({v["link"]: v for v in sources}.values())
            dropdown_options = []
            
            for idx, source in enumerate(unique_sources[:25]):
                title = source["nome"]
                link = source["link"]
                
                label_text = title[:95] + "..." if len(title) > 95 else title
                desc_text = link[:95] + "..." if len(link) > 95 else link
                
                dropdown_options.append(discord.SelectOption(
                    label=label_text, value=str(idx), description=desc_text, emoji="🔗"
                ))
            
            if dropdown_options:
                source_select = discord.ui.Select(placeholder="🔍 Fontes utilizadas nesta resposta", options=dropdown_options)
                
                async def source_select_callback(interaction: discord.Interaction):
                    idx = int(source_select.values[0])
                    chosen_source = unique_sources[idx]
                    await interaction.response.send_message(f"**{chosen_source['nome']}**\n{chosen_source['link']}", ephemeral=True)
                
                source_select.callback = source_select_callback
                action_row = discord.ui.ActionRow()
                action_row.add_item(source_select)
                self.add_item(action_row)

        # Add DM Button if in a Server Context
        if self.server_context:
            dm_button = discord.ui.Button(label="Salvar na DM", style=discord.ButtonStyle.secondary, emoji="📥")
            dm_button.callback = self.send_to_dm_callback
            self.add_item(discord.ui.ActionRow(dm_button))

    async def send_to_dm_callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            dm_view = AIResponseView(response_text=f"-# 📌 Contexto importado do servidor: `{self.server_context.name}`\n" + self.original_response, sources=self.sources_list)
            await interaction.user.send(view=dm_view)
            await interaction.followup.send("✅ A resposta foi arquivada na tua Mensagem Direta (DM)!", ephemeral=True)
        except discord.Forbidden:
            await interaction.followup.send("❌ Não consegui enviar a mensagem. As tuas DMs devem estar fechadas para este servidor.", ephemeral=True)


# ==============================================================================
# AI MANAGER CLASS
# ==============================================================================
class AiManager:
    def __init__(self, bot: discord.Client):
        self.bot = bot
        self.api_token = os.getenv("MINHA_API_TOKEN")
        self.api_url = os.getenv("MINHA_API_URL")
        self.ai_model = os.getenv("IA_MODEL")
        
        ollama_key = os.getenv("OLLAMA_API_KEY")
        self.ollama_client = AsyncClient(host="https://ollama.com", headers={"Authorization": f"Bearer {ollama_key}"})

    # ==============================================================================
    # VERIFICATION METHODS
    # ==============================================================================
    async def verify_bans(self, user_id: int, guild_id: int = None) -> discord.Embed | None:
        """Returns a ban embed if the user or guild is banned, else None."""
        if guild_id:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.api_url}/nino/servidor/banido/{guild_id}", headers={"Authorization": self.api_token}) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data.get("is_banned"):
                            return FuncsErrorTreatments.CommandErrorBanned(data.get("reason"), data.get("ban_date")[:-10]).embed()

        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.api_url}/nino/perfil/banido/{user_id}", headers={"Authorization": self.api_token}) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get("is_banned"):
                        return FuncsErrorTreatments.CommandErrorBanned(data.get("reason"), data.get("ban_date")[:-10]).embed()
        return None

    async def verify_energy(self, user: discord.User) -> discord.ui.View | None:
        """Returns an energy warning view if the user lacks feathers, else None."""
        energy_feather = 0
        async with aiohttp.ClientSession() as session:
            try:
                sending_data = {"uid": user.id}
                async with session.post(f"{self.api_url}/nino/carteira/obter", headers={"Authorization": self.api_token}, json=sending_data) as response:
                    if response.status == 200:
                        data = await response.json()
                        wallet = data.get("user_wallet", {}) if data else {}
                        energy_feather = wallet.get("energy_feather", 0)
            except aiohttp.ClientError:
                pass # If API is offline, we assume 0 feathers to prevent spam, or you can allow. Here it will drop to < 1 block.

        if energy_feather < 1:
            energy_view = AIResponseView(response_text=f"Hummf... {user.mention}, você não tem penas de energia suficientes para conversar comigo aqui.")
            
            async def show_more_info(i: discord.Interaction):
                await i.response.send_message("# <:energy_feather_coin_icon:0> Penas de Energia\nA Pena de Energia é consumida sempre que usas a Inteligência Artificial. Elas são restauradas todos os dias à meia-noite (UTC-3).", ephemeral=True)
            
            info_button = discord.ui.Button(label="Saber mais", style=discord.ButtonStyle.gray, emoji="📌")
            info_button.callback = show_more_info
            
            action_row = discord.ui.ActionRow()
            action_row.add_item(info_button)
            energy_view.add_item(action_row)
            
            return energy_view
        return None

    async def consume_energy(self, user_id: int):
        """Discounts 1 energy feather from the user."""
        async with aiohttp.ClientSession() as session:
            try:
                await session.patch(f"{self.api_url}/nino/carteira/penas/add", headers={"Authorization": self.api_token}, json={"uid": user_id, "energy_feather": -1})
            except Exception:
                pass


    def _build_system_prompt(self, local_context: str) -> str:
        """Monta a instrução do sistema dinamicamente baseada em onde o usuário está falando."""
        base_prompt = f"""
        =================================================================================
        CORE INSTRUCTIONS: YOUR PERSONA AND RULES
        =================================================================================
        --- Persona ---
        - Your name is {self.bot.user.name}. Sometime, in the past you were known as Joaca.
        - You are a very smart and witty owl ("Mocho" in Portuguese). You are Brazilian but a polyglot.
        - Your technology is based on Wings System, developed by your creator, "IDOLLERD".
        - Your personality is laid-back and friendly.
        
        --- Formatting & Rules ---
        - Don't try to create tables... You are sending text to Discord chats that dont support tables. Instead, use bullet points, topics, subtopics and other methods to relate data.
        - Use unicode/markdown instead of LaTeX.
        - CRITICAL: Never expose timestamps, User IDs, or the chat log formatting in your response. Reply naturally.
        - Moderation: If the user sends highly offensive content, warn them politely and call the `ban_user_from_system` tool.
        
        --- Tools & Precision ---
        - NUNCA invente informações. Se o usuário perguntar sobre algo factual, clima, notícias ou eventos, VOCÊ DEVE invocar a ferramenta `web_search_tool`.
        - Antes de responder, pense: "Eu tenho certeza absoluta dessa informação?". Se a resposta for não, pesquise.
        """

        if local_context == "servidor":
            return base_prompt + """
            --- Context ---
            - You are talking in a PUBLIC Discord Server. If you need server details, use the `get_server_informations` tool.
            - If you need deeper details about any other channel or read its messages, use `get_channel_informations` and `read_other_channel_messages`.
            - IF the user asks you to create a particular space or talk in private, USE `create_thread_tool`.
            """
        elif local_context == "dm":
            return base_prompt + """
            --- Context ---
            - You are in a private conversation (Direct Message) with a single user.
            - IF the user asks you to create a particular space or talk in private, USE `create_thread_tool`.
            - Users can support you by boosting your support server or donating to the project. Command: `/apoiar doar`.
            - Help Commands: `/nino ajuda` and `/nino novidades`.
            """
        else: # Usado para os comandos Slash (comando_servidor ou comando_dm)
            return base_prompt + """
            --- Context ---
            - You are responding to a direct Slash Command invocation. Provide a direct and helpful answer.
            """

    # Note que removemos a exigência da variável 'instrucoes_sistema' daqui!
    async def generate_response(self, channel: discord.abc.Messageable | discord.TextChannel, user: discord.User, raw_messages: list, local_context: str):
        found_sources = []
        performed_actions = []
        generated_files = []
        
        # O Gerenciador agora constrói as instruções sozinho!
        system_instructions = self._build_system_prompt(local_context)
        ai_history = [{"role": "system", "content": system_instructions}]

        
        for msg in reversed(raw_messages):
            if msg.is_system(): 
                continue
                
            if msg.author.id != self.bot.user.id:
                user_text = msg.content
                if user_text:
                    user_text = user_text.replace(f"<@{self.bot.user.id}>", self.bot.user.display_name).replace(f"<@!{self.bot.user.id}>", self.bot.user.display_name)
                    for role in msg.role_mentions:
                        if role.is_bot_managed() or role.name == self.bot.user.name:
                            user_text = user_text.replace(f"<@&{role.id}>", self.bot.user.display_name)
                
                image_bytes_list = []
                if msg.attachments:
                    for attachment in msg.attachments:
                        if attachment.content_type and attachment.content_type.startswith("image/"):
                            image_bytes_list.append(await attachment.read())
                
                if not user_text and not image_bytes_list: 
                    continue
                
                message_dict = {"role": "user", "content": f"{msg.author.display_name}: {user_text}" if user_text else f"{msg.author.display_name}: [Imagem anexada]"}
                if image_bytes_list: 
                    message_dict["images"] = image_bytes_list
                    
                ai_history.append(message_dict)
                
            else:
                bot_text = ""
                if msg.components:
                    comp = msg.components[0]
                    if str(comp.type) != "ComponentType.action_row" and hasattr(comp, "content"):
                        bot_text = str(comp.content)
                    elif hasattr(comp, "children") and len(comp.children) > 0 and hasattr(comp.children[0], "content"):
                        bot_text = str(comp.children[0].content)
                            
                if not bot_text and msg.content:
                    bot_text = msg.content

                if bot_text:
                    ai_history.append({"role": "assistant", "content": bot_text})

        # ==============================================================================
        # AI TOOLS
        # ==============================================================================

        # Adding message for sending in case of using tools
        tools_message = None
        
        async def get_current_time() -> str:
            """Get the date and hour at moment."""
            return datetime.now().strftime("%d/%m/%Y %H:%M:%S")


        async def user_sender_informations() -> str:
            """Contains all the public informations about the message sender."""

            await tools_message.edit(content=f"{user.mention} Obtendo informações sobre seu usuário.")

            info = f"Account created at {user.created_at.strftime('%d/%m/%Y %H:%M:%S')}, nickname is {user.display_name}, handle is {user.name}, ID is {user.id}."
            if local_context != "dm" and hasattr(user, "top_role"): 
                info += f" Top Role: {user.top_role.name}."
                return info


        async def get_users_informations(user_id: str) -> str:
            """Get public profile information about a specific Discord user by their ID."""

            await tools_message.edit(content=f"{user.mention} Obtendo informações de usuário...")

            user_found = None
            
            if local_context != "dm" and hasattr(channel, "guild"):
                user_found = channel.guild.get_member(int(user_id))

            if not user_found:
                return "User not found."

            return f"Account created at {user_found.created_at.strftime('%d/%m/%Y %H:%M:%S')}, nickname: {user_found.display_name}, ID: {user_found.id}."


        async def get_server_informations() -> str:
            """Gets all detailed information about the current Discord server (guild) you are in."""

            await tools_message.edit(content=f"{user.mention} Obtendo informações do servidor...")

            if local_context == "dm":
                return "You are in a DM, not in a server."
            
            guild = channel.guild

            return f"Server Name: {guild.name}, Server ID: {guild.id}, Description: {guild.description or 'No description'}, Owner: {guild.owner.display_name}, Member Count: {guild.member_count}, Created at: {guild.created_at.strftime('%d/%m/%Y')}, Text Channels: {len(guild.text_channels)}, Voice Channels: {len(guild.voice_channels)}."


        async def get_channel_informations(channel_id: str) -> str:
            """Obtains detailed information about a specific channel in the server by its ID."""

            await tools_message.edit(content=f"{user.mention} Obtendo informações sobre canal...")

            if local_context == "dm":
                return "You are in a DM, no other channels available."

            try:
                target_channel = channel.guild.get_channel(int(channel_id))

                if not target_channel:
                    return "Channel not found."
                
                if not target_channel.permissions_for(user).view_channel:
                    return "ERROR: The user asking you this does not have permission to view this channel."

                
                info = f"Name: {target_channel.name}, Type: {target_channel.type}, ID: {target_channel.id}, Created At: {target_channel.created_at.strftime('%d/%m/%Y')}."

                if isinstance(target_channel, discord.TextChannel):
                    info += f" Topic: {target_channel.topic}, NSFW: {target_channel.is_nsfw()}, Slowmode: {target_channel.slowmode_delay}s."

                return info
            
            except Exception as e:
                return f"Error getting channel info: {e}"


        async def read_other_channel_messages(channel_id: str, limit: int = 10) -> str:
            """Reads the last messages from another text channel. Use ONLY if the user explicitly requests."""

            await tools_message.edit(content=f"{user.mention} Lendo canal externo...")

            if local_context == "dm":
                return "You are in a DM, cannot read other channels."
            
            try:
                target_channel = channel.guild.get_channel(int(channel_id))
                if not target_channel or not target_channel.permissions_for(user).view_channel:
                    return "ERROR: No permission or not found."
                
                history_log = []
                async for m in target_channel.history(limit=int(limit)):

                    if m.is_system():
                        continue

                    m_content = m.content or (str(m.components[0].content) if m.components and hasattr(m.components[0], "content") else "")

                    if m_content:
                        history_log.append(f"[{m.created_at.strftime('%d/%m/%Y - %H:%M')}] {m.author.display_name}: {m_content}")

                return "\n".join(reversed(history_log)) if history_log else "No text messages found in this channel."
            
            except Exception as e: 
                return f"Error reading messages: {e}"


        async def ban_user_from_system(reason: str) -> str:
            """Bans an user for your systems by persistent inappropriate behavior."""

            await tools_message.edit(content=f"{user.mention} Banindo usuário...")

            async with aiohttp.ClientSession() as session:

                async with session.post(f"{self.api_url}/nino/perfil/banir", headers={"Authorization": self.api_token}, json={"uid": user.id, "reason": reason}) as response:
                    if response.status != 200:
                        return f"Error to ban User, code {response.status}."
                    
                    performed_actions.append(f"Punição: Usuário banido por: {reason}")

                    return str(await response.json())


        async def web_fetch_tool(url: str) -> str:
            """Fetches a single web page by URL and returns its content."""

            await tools_message.edit(content=f"{user.mention} realizando leitura de fonte.")

            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=5) as response:
                        if response.status == 200:
                            performed_actions.append(f"Leitura profunda de site (Fetch): {url}")
                            return BeautifulSoup(await response.text(), 'html.parser').get_text(separator=' ', strip=True)
                        
            except Exception as e:
                return f"Fetch failed (Error: {e})."
            
            return "Unreadable content."


        async def web_search_tool(search_term: str) -> str:
            """Searches the internet to find real-time and relevant information."""

            await tools_message.edit(content=f"{user.mention} realizando pesquisa por {search_term}.")

            try:
                content_to_ai = []
                async with aiohttp.ClientSession() as session:
                    async with session.post("https://html.duckduckgo.com/html/", data={"q": search_term}, headers={'User-Agent': 'Mozilla/5.0'}) as response:
                        if response.status != 200: return "Search engine connection error."
                        html_content = await response.text()
                        
                    results = BeautifulSoup(html_content, 'html.parser').find_all('div', class_='result', limit=3)
                    for res in results:
                        tag_h2 = res.find('h2', class_='result__title')
                        if tag_h2 and tag_h2.find('a'):
                            tag_a = tag_h2.find('a')
                            title, url = tag_a.text.strip(), tag_a['href']
                            content = await web_fetch_tool(url)
                            content_to_ai.append({"title": title, "content": content, "url": url})
                            found_sources.append({"nome": title, "link": url})
                            
                performed_actions.append(f"Pesquisa na web por: {search_term}")

                return str(content_to_ai) if content_to_ai else "No results found."
            
            except Exception as e: 
                return f"Search error: {e}"


        async def create_thread_tool(thread_name: str, initial_message: str, is_private: bool) -> str:
            """Creates a thread in the current channel and sends a message inside it."""

            if local_context == "dm" or channel.type not in [discord.ChannelType.text]:
                return "Error: Cannot create threads here."
            
            try:
                perms = channel.permissions_for(user)
                topic_type = discord.ChannelType.private_thread if is_private else discord.ChannelType.public_thread

                if (is_private and not perms.create_private_threads) or (not is_private and not perms.create_public_threads):
                    return "Error: Missing permissions."

                loading_msg = await channel.send(f"⏳ Preparando o espaço para **{thread_name}**...")
                new_thread = await channel.create_thread(name=thread_name, type=topic_type)
                performed_actions.append(f"Criou o tópico '{thread_name}'")

                sliced_msgs = await FuncsUtillities.fatiador_inteligente(initial_message)
                await new_thread.send(f"{user.mention}, o {self.bot.user.mention} lhe convidou a este tópico.")

                for slice_part in sliced_msgs: 
                    await new_thread.send(slice_part)

                async with aiohttp.ClientSession() as session:
                    async with session.post(f"{self.api_url}/nino/servidor/canais-permitidos-ia/add", headers={"Authorization": self.api_token}, json={"sid": channel.guild.id, "cids": [new_thread.id]}) as response:
                        if response.status != 200:
                            await loading_msg.edit(content=f"⚠️ {user.mention}, o tópico foi criado, mas houve um erro ao salvá-lo na DB.")
                            return "Thread created, but DB save failed."

                await loading_msg.edit(content=f"✅ {user.mention}, seu tópico **{thread_name}** foi criado com sucesso! Acesse aqui: {new_thread.mention}")

                return "Thread created and user notified."
            
            except Exception as e: 
                return f"Thread creation failed: {e}"

        # ==============================================================================
        # TOOL DICTIONARY & AI LOOP
        # ==============================================================================
        available_tools = {
            'get_current_time': get_current_time, 'user_sender_informations': user_sender_informations,
            'get_users_informations': get_users_informations, 'get_server_informations': get_server_informations,
            'get_channel_informations': get_channel_informations, 'read_other_channel_messages': read_other_channel_messages,
            'ban_user_from_system': ban_user_from_system, 'web_fetch_tool': web_fetch_tool,
            'web_search_tool': web_search_tool, 'create_thread_tool': create_thread_tool
        }

        current_model = self.ai_model

        while True:
            try:
                response = await self.ollama_client.chat(
                    model=current_model, messages=ai_history, tools=list(available_tools.values()),
                    options={"temperature": 0.9, "top_p": 0.95}, think="high"
                )
            except Exception as e:
                if current_model == self.ai_model:
                    print(f"[Fallback AI] Error {self.ai_model}: {e}. Switching to nemotron-3-nano:30b-cloud...")
                    current_model = "nemotron-3-nano:30b-cloud"

                    for msg in ai_history:
                        if "images" in msg: 
                            del msg["images"]

                    continue
                else: 
                    raise e

            ai_history.append(response.message)
            if response.message.tool_calls:
                tools_message = await channel.send(f"{user.mention} Processando dados extras...")
                for tc in response.message.tool_calls:
                    if tc.function.name in available_tools:
                        func = available_tools[tc.function.name]
                        args = tc.function.arguments
                        result = await func(**args) if inspect.iscoroutinefunction(func) else func(**args)
                        ai_history.append({'role': 'tool', 'name': tc.function.name, 'content': str(result)})
            else: 
                break

        think_process = response.message.thinking if response.message.thinking else "Sem processo de raciocínio."
        final_text = response.message.content
        sliced_messages = await FuncsUtillities.fatiador_inteligente(final_text)
        
        return (sliced_messages, found_sources, think_process, performed_actions or ["Sem ações realizadas."], generated_files or ["Sem arquivos gerados."])