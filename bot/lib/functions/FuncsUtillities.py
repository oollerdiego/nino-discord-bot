# ====================================================================
# Bibliotecas Nativas (O que já vem no Python)
# ====================================================================
import re
import urllib.request
import urllib.parse
import os
import sqlite3
from random import randint

# ====================================================================
# Bibliotecas de Terceiros (O que você instalou via PIP)
# ====================================================================
import aiohttp
import discord
from discord.ext import commands
from dotenv import load_dotenv

# ====================================================================
# CONFIGURAÇÕES GERAIS E VARIÁVEIS
# ====================================================================
load_dotenv()
nino_token = os.getenv("OFFICIAL_KEY")
texto_gerentes = os.getenv("NINO_MANAGERS", "")
url_minha_api = os.getenv("MINHA_API_URL")
token_minha_api = os.getenv("MINHA_API_TOKEN")

# Transformação inteligente da lista de gerentes
nino_managers = [int(id_texto) for id_texto in texto_gerentes.split(",")] if texto_gerentes else []


# ====================================================================
# COMPILAÇÃO GLOBAL DE REGEX (Melhoria de Performance)
# ====================================================================
def criar_padrao_leetspeak(palavra: str) -> str:
    mapa_caracteres = {
        'a': r'[aA@4]', 'e': r'[eE3]', 'i': r'[iI1!]', 'o': r'[oO0]',
        's': r'[sS5$]', 't': r'[tT7]', 'c': r'[cCkK]', 'g': r'[gG69]', 'b': r'[bB8]'
    }
    padrao = r'\b'
    for letra in palavra.lower():
        if letra in mapa_caracteres:
            padrao += mapa_caracteres[letra]
        else:
            padrao += re.escape(letra)
        padrao += r'[\W_]*' 
    padrao += r'\b'
    return padrao

# O computador monta a lista de palavrões apenas UMA vez quando o bot liga!
BADWORDS = [
    "fazer um sexo", "fazer sexo", "um anal", "sex", "puta", "vadia", "porra", 
    "vagabundo", "viado", "gay", "seu preto", "seu pretinho", "seu negro", 
    "seu imundo", "seu escravo", "cu", "seu arrobado", "sua arrombada", 
    "retardada", "retardado", "massacre", "assassinar", "nazi", "nazista"
]
PADROES_FORTES = [criar_padrao_leetspeak(word) for word in BADWORDS]
PATTERN_CENSURA_COMPLETO = '|'.join(PADROES_FORTES)


# ====================================================================
# FUNÇÕES DE UTILIDADE
# ====================================================================
async def taking_channel_permission_for_ai(server_id: int) -> list[int] | str:
    """Retorna os canais permitidos para a IA funcionar, pucando da API própria"""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{url_minha_api}/nino/servidor/canais-permitidos-ia/{server_id}", headers={"Authorization": token_minha_api}) as response:
                if response.status != 200:
                    return print("Erro ao obter canais permitidos, ", response.status)
                
                data: dict = await response.json()
                channels: list[int] = data.get("allowed_channels")
                return channels
    except Exception as e:
        print(f"Erro em taking_channel_permission: {e}")
        return []


def get_if_have_badword_on_string(phrase: str) -> tuple[bool, str, str, str | None]:
    """Verifica se há palavras bloqueadas usando o padrão global pré-compilado"""
    found_words = re.findall(PATTERN_CENSURA_COMPLETO, phrase, re.IGNORECASE)
    
    if found_words:
        censured_phrase = re.sub(PATTERN_CENSURA_COMPLETO, "[block]", phrase, flags=re.IGNORECASE)
        palavras_achadas = ", ".join([w.strip() for w in found_words if w.strip()])
        
        return (True, palavras_achadas, censured_phrase, "[Conteúdo bloqueado pelo sistema de segurança]")
    
    return (False, "Nada encontrado", phrase, None)


async def get_emojis_from_joaca():
    url = 'https://discord.com/api/v10/applications/0/emojis'
    headers = {'Authorization': f'Bot {nino_token}'}
    joaca_emojis_raw_list = []
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as response:
            if response.status == 200:
                dados = await response.json()
                emojis = dados.get('items', [])
                
                for emoji in emojis:
                    emoji_id = emoji.get('id')
                    emoji_name = emoji.get('name')
                    
                    if emoji.get('animated'):
                        joaca_emojis_raw_list.append(f'<a:{emoji_name}:{emoji_id}>')
                    else:
                        joaca_emojis_raw_list.append(f'<:{emoji_name}:{emoji_id}>')
            else:
                print(f'Falha ao recuperar emojis: {response.status}')
                
    return ', '.join(joaca_emojis_raw_list)


def scape_quotes(texto: str):
    return texto.replace('"', '\"').replace("'","\'")
    

def search_on_youtube(name: str):
    """Retorna o link do YouTube da pesquisa sugerida."""
    name_to_search = urllib.parse.quote_plus(name)
    search_link = f"https://www.youtube.com/results?search_query={name_to_search}"
    html = urllib.request.urlopen(search_link)
    videos_ids = re.findall(r"watch\?v=(\S{11})", html.read().decode("utf-8"))
    
    if not videos_ids:
        return None
        
    choice = randint(0, min(4, len(videos_ids) - 1))
    return f'https://www.youtube.com/watch?v={videos_ids[choice]}'


async def get_info_emoji(emoji: str):
    """Extrai as informações (ID, Nome, Link) de um emoji personalizado"""
    match = re.search(r"<a?:(\w+):(\d+)>", emoji)
    
    if match:
        emoji_name = match.group(1)
        emoji_id = match.group(2)
        emoji_mention = match.string
        extension_format = ".gif" if match.string.startswith("<a") else ".png"
        emoji_url = f"https://cdn.discordapp.com/emojis/{emoji_id}{extension_format}"

        return {
            "name": emoji_name,
            "id": emoji_id,
            "mention": emoji_mention,
            "url": emoji_url
        }
    return None


import re

async def get_multiple_emojis(texto: str):
    """Extrai as informações de VÁRIOS emojis em um texto."""
    emojis_encontrados = []
    
    # Procura por todos os emojis no texto
    matches = re.finditer(r"<(a?):(\w+):(\d+)>", texto)
    
    for match in matches:
        is_animated = bool(match.group(1)) # Se tiver o 'a', é animado
        emoji_name = match.group(2)
        emoji_id = match.group(3)
        
        extension_format = ".gif" if is_animated else ".png"
        emoji_url = f"https://cdn.discordapp.com/emojis/{emoji_id}{extension_format}"
        
        # Adiciona na nossa lista
        emojis_encontrados.append({
            "name": emoji_name,
            "url": emoji_url,
            "animated": is_animated
        })
        
    return emojis_encontrados


async def fatiador_inteligente(texto: str, limite: int = 1900) -> list:
    pedacos = []
    em_bloco_de_codigo = False
    linguagem_codigo = ""

    while len(texto) > limite:
        ponto_corte = texto.rfind('\n\n', 0, limite)
        separador = '\n\n'
        
        if ponto_corte == -1:
            ponto_corte = texto.rfind('\n', 0, limite)
            separador = '\n'
        if ponto_corte == -1:
            ponto_corte = texto.rfind('. ', 0, limite)
            separador = '. '
        if ponto_corte == -1:
            ponto_corte = texto.rfind(' ', 0, limite)
            separador = ' '
        if ponto_corte == -1:
            ponto_corte = limite
            separador = ''

        pedaco = texto[:ponto_corte]
        texto = texto[ponto_corte:]

        qnt_crases = pedaco.count('```')
        if qnt_crases % 2 != 0:
             em_bloco_de_codigo = not em_bloco_de_codigo

        if em_bloco_de_codigo and qnt_crases > 0:
            blocos = pedaco.split('```')
            linhas = blocos[-1].split('\n', 1)
            linguagem_codigo = linhas[0].strip() if len(linhas) > 1 else ""

        if em_bloco_de_codigo:
            if not pedaco.endswith('\n'):
                pedaco += '\n'
            pedaco += '```'

        pedacos.append(pedaco.strip())

        if separador and texto.startswith(separador):
            texto = texto[len(separador):]

        if em_bloco_de_codigo and texto:
            texto = f'```{linguagem_codigo}\n' + texto
            em_bloco_de_codigo = False

    if texto:
        pedacos.append(texto.strip())

    return [p for p in pedacos if p]


async def construir_historico_ia(mensagens_brutas: list[discord.Message], bot_user: discord.ClientUser) -> list:
    historico_ia = []

    for msg in reversed(mensagens_brutas):
        if msg.is_system():
            continue
            
        # Verifica se a mensagem é do usuário (se não for o bot)
        if msg.author.id != bot_user.id:
            texto_usuario = msg.content
            
            # Limpeza das menções ao bot (só faz se tiver texto)
            if texto_usuario:
                texto_usuario = texto_usuario.replace(f"<@{bot_user.id}>", bot_user.display_name)
                texto_usuario = texto_usuario.replace(f"<@!{bot_user.id}>", bot_user.display_name)
                
                for role in msg.role_mentions:
                    if role.is_bot_managed() or role.name == bot_user.name:
                        texto_usuario = texto_usuario.replace(f"<@&{role.id}>", bot_user.display_name)

            # NOVA LÓGICA: Pega as imagens da mensagem atual do loop
            attachments_em_bytes = []
            if msg.attachments:
                for attachment in msg.attachments:
                    if attachment.content_type and attachment.content_type.startswith("image/"):
                        imagem_bytes = await attachment.read()
                        attachments_em_bytes.append(imagem_bytes)

            # Se a pessoa não mandou texto nem imagem, ignoramos a mensagem
            if not texto_usuario and not attachments_em_bytes:
                continue

            # Monta o bloquinho de histórico da mensagem
            mensagem_dict = {
                "role": "user",
                "content": f"{msg.author.display_name}: {texto_usuario}" if texto_usuario else f"{msg.author.display_name}: [Imagem anexada]"
            }

            # Se encontrou alguma imagem pronta em bytes, adiciona no dicionário
            if attachments_em_bytes:
                mensagem_dict["images"] = attachments_em_bytes

            historico_ia.append(mensagem_dict)
            
        # Se a mensagem for do bot (Nino)
        else:
            texto_bot = ""
            
            if msg.components:
                componente_principal = msg.components[0]
                
                if str(componente_principal.type) != "ComponentType.action_row" and hasattr(componente_principal, "content"):
                    texto_bot = str(componente_principal.content)
                    
                elif hasattr(componente_principal, "children") and len(componente_principal.children) > 0:
                    primeiro_filho = componente_principal.children[0]
                    if hasattr(primeiro_filho, "content"):
                        texto_bot = str(primeiro_filho.content)
            
            if not texto_bot and msg.content:
                texto_bot = msg.content
                
            if texto_bot:
                historico_ia.append({
                    "role": "assistant",
                    "content": texto_bot
                })
    
    return historico_ia