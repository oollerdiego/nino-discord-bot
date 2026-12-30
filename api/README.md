# Apeibim — API do Nino

API em FastAPI que guardava o estado do Nino v1 (perfis, carteiras de penas, configurações e banimentos por servidor) em SQLite. Veja o README da raiz para a história completa, incluindo o aprendizado sobre o bypass do middleware de segurança.

Rodar: `pip install -r requirements.txt`, copie `.env.example` para `.env`, preencha e execute `uvicorn main:app --port 8000`. Os bancos de produção não acompanham o repositório; crie as tabelas em `data/db/` a partir das consultas no código.
