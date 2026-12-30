from datetime import datetime

import fastapi
import aiosqlite
from fastapi import Security
from fastapi.security import APIKeyHeader
from fastapi.responses import JSONResponse
from pydantic import BaseModel

esquema_seguranca = APIKeyHeader(name="Authorization", auto_error=False)

router_perfil = fastapi.APIRouter(
    prefix="/nino/perfil",
    tags=["Perfil do Usuário"],
    dependencies=[Security(esquema_seguranca)]
)


class PostProfileRequest(BaseModel):
    uid: int

class PostProfileReturn(BaseModel):
    about_me: str
    banner_url: str
    profile_color: str
    user_experience: int
    gave_prestige: int

@router_perfil.post("/obter", description="Busca o perfil do usuário", response_model=PostProfileReturn)
async def get_perfil(data: PostProfileRequest):
    
    uid = data.uid
    
    async with aiosqlite.connect("./data/db/user_configurations.db") as db:
        
        async with db.execute("SELECT * FROM user_profile WHERE uid = ?", (uid,)) as cursor:
            row = await cursor.fetchone()
            
        if row is None:
            # Insere apenas o UID para o banco gerar os defaults
            await db.execute("INSERT INTO user_profile (uid) VALUES (?)", (uid,))
            await db.commit()
            
            # Busca o usuário de novo para pegar a linha completa com os defaults
            async with db.execute("SELECT * FROM user_profile WHERE uid = ?", (uid,)) as cursor:
                row = await cursor.fetchone() 

        _, about_me, banner_url, profile_color, user_experience, gave_prestige = row
        
        response = {
            "about_me": about_me,
            "banner_url": banner_url,
            "profile_color": profile_color,
            "user_experience": user_experience,
            "gave_prestige": gave_prestige
        }

    # Devolve a resposta pronta
    return response


class PatchProfileRequest(BaseModel):
    uid: int
    about_me: str
    banner: str
    color: str

class PatchProfileReturn(BaseModel):
    detail: str

@router_perfil.patch("/atualizar", description="Atualiza o perfil do usuário", response_model=PatchProfileReturn)
async def update_profile(data: PatchProfileRequest):
    async with aiosqlite.connect("data/db/user_configurations.db") as db:
        async with db.execute("UPDATE user_profile SET about_me = ?, banner_url = ?, profile_color =? WHERE uid = ?", (data.about_me, data.banner, data.color, data.uid)) as cursor:
            await db.commit()
            return {"detail": "Perfil atualizado com sucesso."}


class GetUserBannedReturn(BaseModel):
    is_banned: bool
    reason: str
    ban_date: str

@router_perfil.get('/banido/{uid}', response_model=GetUserBannedReturn)
async def get_user_banned(uid: int):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        async with db.execute("SELECT reason, ban_date FROM banned_users WHERE uid = ?", (uid,)) as cursor:
            data = await cursor.fetchone()
            
            if data:
                response = {
                    "is_banned": True,
                    "reason": data[0],
                    "ban_date": data[1]
                }
            else:
                response = {
                    "is_banned": False,
                    "reason": "",
                    "ban_date": ""
                }
            
            return response
        

class GetUserBadgesReturn(BaseModel):
    uid: int
    badges: list[dict]

@router_perfil.get('/emblemas/{uid}', response_model=GetUserBadgesReturn)
async def get_user_badges(uid: int):
    async with aiosqlite.connect("./data/db/user_configurations.db") as db:
        command = "SELECT badge, gain_date FROM user_badges WHERE uid = ?"
        async with db.execute(command, (uid,)) as cursor:
            rows = await cursor.fetchall()
            
            badges_list = []
            for row in rows:
                badges_list.append({
                    "badge": row[0],
                    "gain_date": row[1]
                })

            return {"uid": uid, "badges": badges_list}
        

class PostUserBanRequest(BaseModel):
    uid: int
    reason: str

class PostUserBanReturn(BaseModel):
    sucesso: bool
    mensagem: str

@router_perfil.post('/banir', response_model=PostUserBanReturn)
async def ban_user(dados: PostUserBanRequest):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        ban_date: datetime = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        comando = "INSERT OR REPLACE INTO banned_users (uid, reason, ban_date) VALUES (?, ?, ?)"
        await db.execute(comando, (dados.uid, dados.reason, ban_date))
        await db.commit()
        return {"sucesso": True, "mensagem": "Usuário banido com sucesso."}

@router_perfil.delete('/desbanir/{uid}', response_model=PostUserBanReturn)
async def unban_user(uid: int):
    async with aiosqlite.connect("./data/db/app_configurations.db") as db:
        comando = "DELETE FROM banned_users WHERE uid = ?"
        await db.execute(comando, (uid,))
        await db.commit()
        return {"sucesso": True, "mensagem": "Usuário desbanido."}
    

class PostPrestigeRequest(BaseModel):
    uid: int
    uid_target: int
    reason: str

class PostPrestigeReturn(BaseModel):
    sucesso: bool
    mensagem: str

@router_perfil.post('/prestigiar', response_model=PostPrestigeReturn)
async def prestige_member(data: PostPrestigeRequest):
    async with aiosqlite.connect("./data/db/user_configurations.db") as db:
        gave_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        comando = "INSERT INTO prestiges (uid, uid_target, reason, gave_date) VALUES (?, ?, ?, ?)"
        comando_dois = "INSERT INTO user_profile (uid, gave_prestige) VALUES (?, 1) ON CONFLICT(uid) DO UPDATE SET gave_prestige = 1"
        await db.execute(comando, (data.uid, data.uid_target, data.reason, gave_date))
        await db.execute(comando_dois, (data.uid,))
        await db.commit()
        return {"sucesso": True, "mensagem": "Usuário prestigiado com sucesso."}


class PatchGavePrestigeReturn(BaseModel):
    status: str
    detail: str

@router_perfil.patch("/reset-deu-prestigios", response_model=PatchGavePrestigeReturn)
async def reset_gave_perstige():
    async with aiosqlite.connect("./data/db/user_configurations.db") as db:
        comando = "UPDATE user_profile SET gave_prestige = 0"
        await db.execute(comando)
        await db.commit()
        return {"status": "Sucesso", "detail": "Gave Prestige foi resetado!"}


class GetPrestigeAsSenderReturn(BaseModel):
    uid: int
    quantity: int
    prestiges: list[tuple[int, str, str]]

@router_perfil.get("/prestigios-como-remetente/{uid}", response_model=GetPrestigeAsSenderReturn)
async def get_prestiges_as_sender(uid: int):
    """Retorna uma lista de tuplas dos prestígios que o usuário deu a alguém."""
    async with aiosqlite.connect("./data/db/user_configurations.db") as db:
        query = "SELECT uid_target, reason, gave_date FROM prestiges WHERE uid = ? ORDER BY gave_date DESC"
        async with db.execute(query, (uid,)) as cursor:
            rows = await cursor.fetchall()

        return {
            "uid": uid,
            "quantity": len(rows),
            "prestiges": rows
        }


class GetPrestigeAsReceiverReturn(BaseModel):
    uid_target: int
    quantity: int
    prestiges: list[tuple[int, str, str]]

@router_perfil.get("/prestigios-como-receptor/{uid_target}", response_model=GetPrestigeAsReceiverReturn)
async def get_prestiges_as_receiver(uid_target: int):
    """Retorna uma lista de tuplas dos prestígios que o usuário recebeu."""
    async with aiosqlite.connect("./data/db/user_configurations.db") as db:
        query = "SELECT uid, reason, gave_date FROM prestiges WHERE uid_target = ? ORDER BY gave_date DESC"
        async with db.execute(query, (uid_target,)) as cursor:
            rows = await cursor.fetchall()

        return {
            "uid_target": uid_target,
            "quantity": len(rows),
            "prestiges": rows
        }


class AddEmblemRequest(BaseModel):
    uid: int
    emblem: str

class AddEmblemReturn(BaseModel):
    uid: int
    detail: str

@router_perfil.post("/emblema/add", response_model=AddEmblemReturn)
async def add_user_emblem(data: AddEmblemRequest):
    "Adiciona um emblema para um usuário"

    async with aiosqlite.connect("./data/db/user_configurations.db") as db:
        query = "INSERT OR IGNORE INTO user_badges (uid, badge, gain_date) VALUES (?, ?, ?)"
        gain_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        await db.execute(query, (data.uid, data.emblem.strip(), gain_date))
        await db.commit()

    return {
        "uid": data.uid,
        "detail": "Sucesso!"
    }


class RemoveEmblemRequest(BaseModel):
    uid: int
    emblem: str

class RemoveEmblemReturn(BaseModel):
    uid: int
    detail: str

@router_perfil.delete("/emblema/delete", response_model=RemoveEmblemReturn)
async def delete_user_emblem(data: RemoveEmblemRequest):
    "Deleta um emblema para um usuário"

    async with aiosqlite.connect("./data/db/user_configurations.db") as db:
        query = "DELETE FROM user_badges WHERE uid = ? AND badge = ?"
        await db.execute(query, (data.uid, data.emblem.strip()))
        await db.commit()

    return {
        "uid": data.uid,
        "detail": "Sucesso!"
    }

