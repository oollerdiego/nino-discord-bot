import fastapi
import aiosqlite
from pydantic import BaseModel
from fastapi import Security
from fastapi.security import APIKeyHeader
from fastapi.responses import JSONResponse

sec_scheme = APIKeyHeader(name="Authorization", auto_error=False)

nino_router = fastapi.APIRouter(
    prefix="/nino/carteira",
    tags=["Carteira do Usuário"],
    dependencies=[Security(sec_scheme)]
)


class PostWalletRequest(BaseModel):
    uid: int

class PostWalletReturn(BaseModel):
    uid: int
    user_wallet: dict

@nino_router.post("/obter", response_model=PostWalletReturn, description="Obtém ou cria os dados da carteira do usuário")
async def return_or_create_user_wallet(dados: PostWalletRequest):
    
    # Abre a conexão assíncrona com o banco
    async with aiosqlite.connect("./data/db/user_configurations.db") as db:
        try:
            # Tenta buscar a carteira do usuário enviada no "envelope" JSON
            async with db.execute("""SELECT * FROM user_wallet WHERE uid = ?""", (dados.uid,)) as cur:
                resultado = await cur.fetchone()
                
                # A mágica do "Find or Create" acontece aqui
                if resultado is None:
                    # Se não existe, cria a carteira com todos os valores zerados
                    await db.execute(
                        """INSERT INTO user_wallet (uid, normal_feather, golden_feather, energy_feather) VALUES (?, 0, 0, 20)""",
                        (dados.uid,)
                    )
                    await db.commit() # Carimba e salva a criação no arquivo
                    
                    # Define os valores zerados para enviarmos de volta ao bot
                    uid = dados.uid
                    normal_feather = 0
                    golden_feather = 0
                    energy_feather = 20
                else:
                    # Se a carteira já existe, apenas desempacota os dados do banco
                    uid, normal_feather, golden_feather, energy_feather = resultado

        except Exception as e:
            # Mostra o erro no seu terminal para ajudar a debugar, mas esconde do usuário
            print(f"Erro no banco de dados: {e}") 
            # return JSONResponse(status_code=500, content={"detail": "Ocorreu um erro interno no servidor."})

    # Monta a resposta padronizada
    response = {
        "uid": uid,
        "user_wallet": {
            "normal_feather": normal_feather,
            "golden_feather": golden_feather,
            "energy_feather": energy_feather
        }
    }
    
    return response


class PatchWalletAddRequest(BaseModel):
    uid: int
    normal_feather: int | None = None
    golden_feather: int | None = None
    energy_feather: int | None = None

@nino_router.patch("/penas/add", description="Soma ou subtrai Penas da Carteira dinamicamente")
async def add_feathers(dados: PatchWalletAddRequest):
    
    # Pega apenas as penas que você REALMENTE enviou no JSON
    campos_para_adicionar = dados.model_dump(exclude_unset=True, exclude_none=True)
    
    # Retira o uid do grupo (ele é obrigatório, então com certeza estará aqui)
    uid = campos_para_adicionar.pop("uid")
    
    # Se mandou só o ID e esqueceu das penas, cancela a operação
    if not campos_para_adicionar:
        return JSONResponse(status_code=400, content={"detail": "Nenhum valor de pena foi enviado para soma/subtração."})

    # Monta a matemática do SQL de forma dinâmica
    lista_campos_sql = []
    for nome_da_coluna in campos_para_adicionar.keys():
        lista_campos_sql.append(f"{nome_da_coluna} = MAX(0, {nome_da_coluna} + ?)")
        
    texto_set_sql = ", ".join(lista_campos_sql)
    valores_sql = list(campos_para_adicionar.values())

    # Execução no banco de dados
    async with aiosqlite.connect("./data/db/user_configurations.db") as db:
        try:
            if uid == 0:
                # CENA A: Modo Global (Afeta todo mundo)
                query = f"UPDATE user_wallet SET {texto_set_sql}"
                cursor = await db.execute(query, valores_sql)
            else:
                # CENA B: Modo Individual (Afeta só o usuário específico)
                query = f"UPDATE user_wallet SET {texto_set_sql} WHERE uid = ?"
                valores_sql.append(uid) # Coloca o ID no final da lista para o WHERE
                cursor = await db.execute(query, valores_sql)

            if cursor.rowcount == 0:
                return JSONResponse(status_code=404, content={"detail": "Usuário não encontrado."})
            
            # Salva a alteração física no arquivo
            await db.commit()

            if uid == 0:
                response = {
                    "success": True,
                    "detail": "O modo global foi ativado! Penas atualizadas para todos.",
                    "updated_accounts": cursor.rowcount
                }
            else:
                # Pesquisa os dados atualizados para devolver pro bot
                async with db.execute("""SELECT * FROM user_wallet WHERE uid = ?""", (uid,)) as cur:
                    resultado = await cur.fetchone()
                    
                    if resultado is None:
                        return JSONResponse(status_code=404, content={"detail": "Falha ao ler os dados atualizados."})
                        
                    _, normal_feather, golden_feather, energy_feather = resultado

                response = {
                    "uid": uid,
                    "user_wallet": {
                        "normal_feather": normal_feather, 
                        "golden_feather": golden_feather, 
                        "energy_feather": energy_feather
                    }
                }
                
        except Exception as e:
            print(f"Erro no banco: {e}")
            return JSONResponse(status_code=500, content={"detail": "Erro interno no banco de dados."})

    return response


class PatchWalletSetRequest(BaseModel):
    uid: int
    normal_feather: int | None = None
    golden_feather: int | None = None
    energy_feather: int | None = None

@nino_router.patch("/penas/set", description="Define valores exatos na carteira")
async def set_feathers(dados: PatchWalletSetRequest):
    
    # Pega apenas os campos que você REALMENTE enviou no JSON
    campos_para_atualizar = dados.model_dump(exclude_unset=True, exclude_none=True)
    
    # Remove o uid desse grupo para não tentar dar um SET no ID
    uid = campos_para_atualizar.pop("uid", 0)
    
    # Se você mandou só o uid e nenhuma pena, paramos por aqui com um aviso
    if not campos_para_atualizar:
        return JSONResponse(status_code=400, content={"detail": "Nenhum valor de pena foi enviado para alteração."})

    # Monta o texto do SQL automaticamente baseado no que foi enviado
    lista_campos_sql = []
    for nome_da_coluna in campos_para_atualizar.keys():
        lista_campos_sql.append(f"{nome_da_coluna} = ?")
        
    texto_set_sql = ", ".join(lista_campos_sql)
    valores_sql = list(campos_para_atualizar.values())

    # Execução no banco de dados
    async with aiosqlite.connect("./data/db/user_configurations.db") as db:
        try:
            if uid == 0:
                # Modo Global: Cria o comando UPDATE dinâmico para todos
                query = f"UPDATE user_wallet SET {texto_set_sql}"
                cursor = await db.execute(query, valores_sql)
            else:
                # Modo Individual: Cria o comando UPDATE dinâmico com o WHERE
                query = f"UPDATE user_wallet SET {texto_set_sql} WHERE uid = ?"
                valores_sql.append(uid) # Adiciona o ID no final da lista de valores
                cursor = await db.execute(query, valores_sql)
            
            if cursor.rowcount == 0:
                return JSONResponse(status_code=404, content={"detail": "Nenhum usuário encontrado para atualizar."})
            
            await db.commit()
            
            # CENA A: Retorno Global
            if uid == 0:
                return {
                    "success": True,
                    "detail": "O modo global foi ativado! Carteiras atualizadas com sucesso.",
                    "updated_accounts": cursor.rowcount
                }
                
            # CENA B: Retorno Individual
            else:
                async with db.execute("""SELECT * FROM user_wallet WHERE uid = ?""", (uid,)) as cur:
                    resultado = await cur.fetchone()
                    
                    if resultado is None:
                        return JSONResponse(status_code=404, content={"detail": "Falha ao ler os dados atualizados."})
                        
                    _, normal_feather, golden_feather, energy_feather = resultado

                return {
                    "uid": uid,
                    "user_wallet": {
                        "normal_feather": normal_feather, 
                        "golden_feather": golden_feather, 
                        "energy_feather": energy_feather
                    }
                }
       
        except Exception as e:
            print(e)
            return JSONResponse(status_code=500, content={"detail": "Erro interno no banco de dados."})