# Nino — bot de Discord (v1, descontinuado)

O **Nino** foi um bot de Discord que desenvolvi e mantive de **2022 a 2026**, com usuários reais. Ele nasceu como projeto de aprendizado e cresceu até virar um produto completo: comandos de administração, perfil de usuário, economia própria, loja com pagamento via Pix e IA conversacional.

## Por que foi descontinuado

O Nino nasceu como **projeto de estudo** — e, como estudo, ele passou das expectativas: virou produto com usuários reais, API própria, economia interna e loja. O problema foi a régua mudar no meio do caminho sem o planejamento acompanhar.

O peso real foi o negócio. Depois que ele deixou de ser estudo e virou projeto real, passou a exigir investimento cada vez maior — tempo, manutenção, atualização atrás de atualização — e o retorno não vinha do jeito que precisava vir. A monetização entrou depois, aos poucos (doações e loja de Penas via Pix), sem um modelo planejado de quem pagaria, quanto e por quê.

A parte técnica cobrou junto: a base inicial funcionava, mas não era o que eu queria escalar. Sem modularização e reaproveitamento de verdade, cada mudança virava retrabalho — mudar aqui, mudar ali, de novo e de novo — e manter o Nino ficou chato, repetitivo e estressante. Como um professor meu resumiu: o que mais pesa em projetos quando escalam é a falta de planejamento.

Com isso, decidi encerrar o Nino e focar em outras coisas — principalmente na faculdade e em novos projetos pessoais. A lição que ficou: construir eu já sabia; o que faltou foi planejar — o negócio e a arquitetura para manter e escalar — antes de crescer o produto. Este repositório é a **versão final que rodou em produção**, publicada como portfólio e registro de como ele funcionava por trás. Não está mais no ar.

## Números

- **~5.500 linhas** de Python no bot, 27 arquivos organizados em cogs por domínio
- **65+ comandos** (slash, menus de contexto e comandos instaláveis no usuário)
- **API própria** em FastAPI, ~850 linhas, 28 rotas
- IA conversacional com **Ollama** e **Hugging Face**, com busca web
- Loja com **Pix via Mercado Pago** e moeda interna ("Penas de Energia")

## Arquitetura

```
Discord ──► bot/ (discord.py)
               │  HTTP + header Authorization (token compartilhado)
               ▼
            api/ (FastAPI "Apeibim") ──► SQLite (perfis, carteiras, servidores)
               │
bot também fala direto com: Ollama/Hugging Face (IA), Mercado Pago (Pix)
```

O bot **não guarda estado próprio**: perfil, carteira de penas, emblemas, prestígios, banimentos e configurações por servidor vivem na API. Cada chamada do bot manda o token no header `Authorization`, e a API confere com `secrets.compare_digest` num middleware global. A documentação da API (`/docs`) fica atrás de HTTP Basic.

### Como funcionava por trás

- **Penas de Energia** eram o "combustível" da IA: cada resposta custava 1 pena, recarregada por tarefa agendada. A carteira (penas normais, douradas e de energia) ficava na API; o bot só debitava.
- **Perfil** com "sobre mim", banner, cor, emblemas e **prestígios** (um usuário prestigiando outro, com motivo) — tudo montado a partir de 3 chamadas à API.
- **Validação em todo comando**: antes de executar, o bot perguntava à API se o servidor ou o usuário estavam banidos do Nino.
- **Loja**: pacotes de penas pagos via Pix (Mercado Pago); o pagamento confirmado creditava a carteira pela API.
- **Administração de servidor**: canais, categorias, cargos, membros, mensagens e embeds, mais "auto-publicar" e canal de registros configuráveis por servidor.

## Um aprendizado honesto: o bypass do middleware

O middleware de segurança da API liberava a requisição **sem conferir o token** se o IP de origem ou o header `Origin` estivessem numa lista permitida. Isso foi pensado para o site do projeto chamar a API pelo navegador — mas `Origin` é um header que qualquer cliente fora do navegador pode forjar. Na prática, quem soubesse um domínio da lista passava direto.

Hoje eu sei nomear o erro: **autenticação não pode confiar em header que o cliente controla**. A correção seria exigir o token sempre e tratar CORS como o que ele é (uma regra para navegadores, não uma barreira de segurança). Deixei o código como estava em produção, com este registro, porque esconder o erro ensinaria menos do que mostrá-lo.

Outros aprendizados do projeto: planejar antes de crescer (o motivo do encerramento), separar estado numa API própria foi um acerto que facilitou tudo, e monetização só com doação voluntária não sustenta um bot.

## Como rodar localmente

Pré-requisitos: Python 3.11+, um bot criado no Discord Developer Portal e as chaves dos serviços que for usar.

```bash
# 1) API
cd api
pip install -r requirements.txt
cp .env.example .env   # preencha API_TOKEN, ADMIN_USER, ADMIN_PASS
uvicorn main:app --port 8000

# 2) Bot (outro terminal)
cd bot
pip install -r requirements.txt
cp .env.example .env   # APP_KEY, MINHA_API_URL, MINHA_API_TOKEN (mesmo da API), etc.
python main.py
```

Observações honestas para quem for rodar:

- Os bancos SQLite **não acompanham o repositório** (tinham dados de usuários reais). A API espera os arquivos em `api/data/db/`; sem eles, as rotas que acessam o banco vão falhar até você criar as tabelas a partir das consultas no código.
- IDs de servidor/canais/usuários que estavam hardcoded viraram placeholder (`0`) — ajuste para os seus ou mova para o `.env`.
- Sem as chaves de Ollama/Hugging Face/Mercado Pago, os comandos de IA e da loja não funcionam; o restante sim.

## Estrutura

- `bot/` — o bot (discord.py): `commands/` por domínio (IA, administração, públicos, loja, privados, tarefas), `lib/functions/` com validações e montagem de perfil.
- `api/` — a API (FastAPI): `routes/` de perfis, servidores e carteira; middleware de segurança em `main.py`.

## Status

Descontinuado em 2026. Código publicado como portfólio, sem suporte e sem garantia de funcionamento com as APIs atuais do Discord.
