#  IMPORTAÇÕES NATIVAS DO PYTHON (Vêm de fábrica)
import os
import secrets
import importlib

# IMPORTAÇÕES DE TERCEIROS (Instaladas via pip)
import fastapi
import uvicorn
from fastapi import Request, Depends, HTTPException, status
from fastapi.security import APIKeyHeader, HTTPBasic, HTTPBasicCredentials
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# CONFIGURAÇÕES E VARIÁVEIS DE AMBIENTE
load_dotenv()

TOKEN_SECRETO = os.getenv("API_TOKEN")
ADMIN_USER = os.getenv("ADMIN_USER") 
ADMIN_PASS = os.getenv("ADMIN_PASS")

ATIVAR_BYPASS_IP = False
IPS_PERMITIDOS = ["127.0.0.1"] # DOIS POSSIVEIS BUGS: IP E API DOCS COM BYPASS DE TOKEN > VERIFICAR TOKEN E DEPOIS SE É PERMITIDO AS ORIGENS
SITES_PERMITIDOS = ["https://seu-site.exemplo.com", "https://sua-api.exemplo.com"]

# INICIALIZAÇÃO DO APLICATIVO E FERRAMENTAS
app = fastapi.FastAPI(title="API do meu negócio, Diego.", docs_url=None)
sec_browser = HTTPBasic()
sec_scheme = APIKeyHeader(name="Authorization", auto_error=False)

# MIDDLEWARES (Os seguranças da porta)
app.add_middleware(
    CORSMiddleware,
    allow_origins=SITES_PERMITIDOS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def seguranca_global(request: Request, call_next):
    if request.method == "OPTIONS":
        return await call_next(request)
    
    public_routes = ["/", "/docs", "/openapi.json", "/redoc"]
    if request.url.path in public_routes:
        return await call_next(request)

    cliente_ip = request.client.host
    print("IP origem de requisição: " + cliente_ip if cliente_ip else "Sem IP visível")
    origem_site = request.headers.get("origin")
    print("Site origem de requisição: " + origem_site if origem_site else "Sem Origem Visível")


    if ATIVAR_BYPASS_IP == True:
            ip_liberado = True
    else:
        ip_liberado = cliente_ip in IPS_PERMITIDOS 

    site_liberado = origem_site in SITES_PERMITIDOS

    if ip_liberado == False and site_liberado == False:
        
        token_enviado = request.headers.get("Authorization")
        
        if not token_enviado:
            return JSONResponse(
                status_code=403, 
                content={"detail": "Acesso bloqueado. Você não é um site confiável e não enviou o Token."}
            )
        
        if not secrets.compare_digest(token_enviado, TOKEN_SECRETO):
            return JSONResponse(status_code=401, content={"detail": "Token inválido."})

    # Se chegou até aqui, ou era um IP local, ou era um site confiável, ou tinha o Token certo!
    return await call_next(request)

# FUNÇÕES AUXILIARES (Como o guarda-costas da documentação)
def verify_credentials(credentials: HTTPBasicCredentials = Depends(sec_browser)):
    # Correção aplicada aqui para usar as variáveis seguras!
    correct_user = secrets.compare_digest(credentials.username, ADMIN_USER)
    correct_password = secrets.compare_digest(credentials.password, ADMIN_PASS)

    if not (correct_user and correct_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Acesso negado",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username

# ROTAS (Os endereços que o usuário acessa)
@app.get("/docs", include_in_schema=False)
async def documentacao_segura(usuario: str = Depends(verify_credentials)):
    return get_swagger_ui_html(openapi_url=app.openapi_url, title="Painel Admin / Negocios")

@app.get("/", description="Get status")
async def status_api():
    response = {"code": 200, "detail": "A API está online e funcionando", "creator": "Diego (IDOLLERD)"}
    return response

# CARREGADOR DINÂMICO DE ROTAS
pasta_rotas = "routes"
for arquivo in os.listdir(pasta_rotas):
    if arquivo.endswith(".py") and arquivo != "__init__.py":
        nome_arquivo = arquivo[:-3] 
        modulo = importlib.import_module(f"{pasta_rotas}.{nome_arquivo}")
        for nome_variavel in dir(modulo):
            variavel = getattr(modulo, nome_variavel)
            if isinstance(variavel, fastapi.APIRouter):
                app.include_router(variavel)

# LIGAÇÃO DO MOTOR PRINCIPAL
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)