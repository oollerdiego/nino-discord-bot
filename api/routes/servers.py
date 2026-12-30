from datetime import datetime

import fastapi
import aiosqlite
from fastapi import Security
from fastapi.security import APIKeyHeader
from fastapi.responses import JSONResponse
from pydantic import BaseModel

esquema_seguranca = APIKeyHeader(name="Authorization", auto_error=False)

router_server = fastapi.APIRouter(
    prefix="/nino/servidor",
    tags=["Servidores"],
    dependencies=[Security(esquema_seguranca)]
)


class GetServerBannedReturn(BaseModel):
    is_banned: bool
    reason: str
    ban_date: str

@router_server.get('/banido/{sid}', response_model=GetServerBannedReturn)
async def get_server_banned(sid: int):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        async with db.execute("SELECT reason, ban_date FROM banned_servers WHERE sid = ?", (sid,)) as cursor:
            data = await cursor.fetchone()
            
            if data:
                response = {
                    "is_banned": True,
                    "reason": data[0],
                    "ban_date": data[1]
                }
                print(response)
            else:
                response = {
                    "is_banned": False,
                    "reason": "",
                    "ban_date": ""
                }
            
            return response


# Molde para banir servidor
class PostServerBanRequest(BaseModel):
    sid: int
    reason: str

# Molde de Saída (O que a API devolve)
class PostServerBanReturn(BaseModel):
    sucesso: bool
    mensagem: str

@router_server.post('/banir', response_model=PostServerBanReturn)
async def ban_server(dados: PostServerBanRequest):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        ban_date: datetime = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        comando = "INSERT OR REPLACE INTO banned_servers (sid, reason, ban_date) VALUES (?, ?, ?)"
        await db.execute(comando, (dados.sid, dados.reason, ban_date))
        await db.commit()
        return {"sucesso": True, "mensagem": "Servidor banido com sucesso."}

@router_server.delete('/desbanir/{sid}', response_model=PostServerBanReturn)
async def unban_server(sid: int):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        comando = "DELETE FROM banned_servers WHERE sid = ?"
        await db.execute(comando, (sid,))
        await db.commit()
        return {"sucesso": True, "mensagem": "Servidor desbanido."}
    

class GetChannelListPermissionAiReturn(BaseModel):
    sid: int
    allowed_channels: list[int]

@router_server.get('/canais-permitidos-ia/{sid}', response_model=GetChannelListPermissionAiReturn)
async def get_allowed_channels(sid: int):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        # Busca todos os cids (canais) vinculados àquele sid (servidor)
        comando = "SELECT cid FROM allowed_channel_for_ai WHERE sid = ?"
        async with db.execute(comando, (sid,)) as cursor:
            linhas_do_banco = await cursor.fetchall()
            
            lista_de_canais = []
            for linha in linhas_do_banco:
                lista_de_canais.append(linha[0])
                
            return {"sid": sid, "allowed_channels": lista_de_canais}


# Molde para receber a lista de canais
class PostAllowedChannelsRequest(BaseModel):
    sid: int
    cids: list[int]

# Molde de Saída (Usar para as duas rotas)
class PostAllowedChannelsReturn(BaseModel):
    sucesso: bool
    mensagem: str

@router_server.post('/canais-permitidos-ia', response_model=PostAllowedChannelsReturn)
async def set_allowed_channels(dados: PostAllowedChannelsRequest):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        # Apaga todos os canais antigos deste servidor
        comando_limpar = "DELETE FROM allowed_channel_for_ai WHERE sid = ?"
        await db.execute(comando_limpar, (dados.sid,))
        
        # Insere a nova lista de canais
        comando_inserir = "INSERT INTO allowed_channel_for_ai (sid, cid) VALUES (?, ?)"
        for cid in dados.cids:
            await db.execute(comando_inserir, (dados.sid, cid))
            
        await db.commit()
        return {"sucesso": True, "mensagem": "Canais configurados com sucesso."}

@router_server.post("/canais-permitidos-ia/add", response_model=PostAllowedChannelsReturn)
async def add_single_channel(data:PostAllowedChannelsRequest):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        
        # Insere a nova lista de canais
        comando_inserir = "INSERT INTO allowed_channel_for_ai (sid, cid) VALUES (?, ?)"
        await db.execute(comando_inserir, (data.sid, data.cids[0]))
            
        await db.commit()
        return {"sucesso": True, "mensagem": "Canal adicionado com Sucesso."}

@router_server.delete('/canais-permitidos-ia/{sid}', response_model=PostAllowedChannelsReturn)
async def clear_allowed_channels(sid: int):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        comando = "DELETE FROM allowed_channel_for_ai WHERE sid = ?"
        await db.execute(comando, (sid,))
        await db.commit()
        return {"sucesso": True, "mensagem": "Todos os canais foram removidos."}


@router_server.delete('/canais-permitidos-ia/{sid}/{cid}', response_model=PostAllowedChannelsReturn)
async def remove_single_allowed_channel(sid: int, cid: int):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        # Deleta apenas a linha exata onde o Servidor E o Canal combinam
        comando = "DELETE FROM allowed_channel_for_ai WHERE sid = ? AND cid = ?"
        await db.execute(comando, (sid, cid))
        await db.commit()
        return {"sucesso": True, "mensagem": "Canal/Tópico específico removido com sucesso da DB."}
    


# Molde de entrada de dados
class PostAutoPublishRequest(BaseModel):
    sid: int
    cids: list[int]

# Molde de saída de dados
class PostAutoPuclishReturn(BaseModel):
    sucesso: bool
    mensagem: str

# Molde de saída específico para a rota GET
class GetAutoPublishReturn(BaseModel):
    sid: int
    cids: list[int]

@router_server.post('/auto-publicar', response_model=PostAutoPuclishReturn)
async def set_auto_publish(data: PostAutoPublishRequest):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        # PRIMEIRO: Apaga todos os canais antigos deste servidor para evitar que canais desmarcados continuem salvos
        comando_limpar = "DELETE FROM auto_publish_channels WHERE sid = ?"
        await db.execute(comando_limpar, (data.sid,))

        # SEGUNDO: Insere a lista nova e atualizada
        comando_inserir = "INSERT INTO auto_publish_channels (sid, cid) VALUES (?, ?)"
        for cid in data.cids:
            await db.execute(comando_inserir, (data.sid, cid))
            
        await db.commit()
        return {"sucesso": True, "mensagem": "Canais de auto-publicação configurados."}

@router_server.delete('/auto-publicar/{sid}', response_model=PostAutoPuclishReturn)
async def clear_auto_publish(sid: int):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        comando = "DELETE FROM auto_publish_channels WHERE sid = ?"
        await db.execute(comando, (sid,))
        await db.commit()
        return {"sucesso": True, "mensagem": "Configuração de auto-publicação removida."}

@router_server.get('/auto-publicar/{sid}', response_model=GetAutoPublishReturn)
async def get_auto_publish(sid: int):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        comando = "SELECT cid FROM auto_publish_channels WHERE sid = ?"
        async with db.execute(comando, (sid,)) as cursor:
            # Pega TODAS as linhas encontradas no banco de dados, em vez de apenas uma
            resultados = await cursor.fetchall()
            
            lista_de_canais = []
            
            # Percorre os resultados e adiciona na lista
            for linha in resultados:
                lista_de_canais.append(linha[0])
                
            # Devolve a lista pronta (se não tiver nada, devolve uma lista vazia [])
            return {"sid": sid, "cids": lista_de_canais}


class GetRegisterChannelReturn(BaseModel):
    sid: int
    cid: int | None
    
@router_server.get("/canal-registros/{sid}", response_model=GetRegisterChannelReturn)
async def get_register_chanel(sid: int):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        async with db.execute("SELECT cid FROM guild_app_system_channel WHERE sid = ?", (sid,)) as cursor: 
            resultado = await cursor.fetchone()
            
            cid = resultado[0] if resultado else None
    
    return {"sid": sid, "cid": cid}


class PostRegisterChannelRequest(BaseModel):
    sid: int
    cid: int

class PostRegisterChannelReturn(BaseModel):
    sid: int
    detail: str

@router_server.post("/canal-registros", response_model=PostRegisterChannelReturn)
async def post_register_chanel(data: PostRegisterChannelRequest):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        
        comando = "INSERT OR REPLACE INTO guild_app_system_channel (sid, cid) VALUES (?, ?)"
        
        await db.execute(comando, (data.sid, data.cid))
        await db.commit()
    
    return {"sid": data.sid, "detail": "O canal de registro foi adicionado com Sucesso!"}