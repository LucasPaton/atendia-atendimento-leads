<p align="center"><img src="docs/banner.svg" width="100%" alt="Suindara: a coruja de balcão que atende pela base da loja e qualifica leads"></p>

<p align="center">
  <a href="https://github.com/LucasPaton/suindara-atendimento-leads/actions/workflows/ci.yml"><img src="https://github.com/LucasPaton/suindara-atendimento-leads/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python_3.12-0B2321?style=flat-square&logo=python&logoColor=34D399" alt="Python 3.12">
  <img src="https://img.shields.io/badge/FastAPI-0B2321?style=flat-square&logo=fastapi&logoColor=34D399" alt="FastAPI">
  <img src="https://img.shields.io/badge/PostgreSQL_+_pgvector-0B2321?style=flat-square&logo=postgresql&logoColor=34D399" alt="PostgreSQL + pgvector">
  <img src="https://img.shields.io/badge/Streamlit-0B2321?style=flat-square&logo=streamlit&logoColor=34D399" alt="Streamlit">
</p>

<img src="atendimento/static/suindara.svg" width="120" align="right" alt="Suindara, coruja branca de fone atrás do balcão">

**Oi, eu sou a Suindara: a coruja de balcão que atende os clientes da loja, responde só com o que a loja sabe e separa quem está pronto para comprar.**

A mascote é uma coruja branca de olhos amarelos, com fone de atendimento e balcão.
Como toda coruja, ela fica de olho: em cada pergunta, no catálogo e em quem está
quase fechando a compra.

Ela atende uma loja **fictícia** de informática e eletrônicos (Pixel Norte Informática).
O cliente pergunta no chat; a Suindara responde **só com o que está no catálogo e
nas políticas da loja** (RAG com PostgreSQL + pgvector), cita as fontes, passa para um
humano quando não deve responder sozinha e, a cada mensagem, **qualifica o lead** (interesse,
orçamento, urgência, intenção de compra) com nota de 0 a 100. Lead quente pode ir direto para
o HubSpot.

Funciona com qualquer LLM compatível com a API da OpenAI (Ollama local e grátis, Groq,
OpenAI...). **Sem LLM e sem chave, tudo roda**: a busca usa um embedding local e a resposta é
montada por modelo de texto com os dados do catálogo. É nesse modo que o CI roda.

**[Arquitetura](#arquitetura) · [Como rodar](#como-rodar) · [Avaliação do RAG](#avaliação-do-rag) · [Design](docs/design.md)**

| Chat | Painel (dados simulados) |
|---|---|
| ![Chat de demonstração](docs/chat.png) | ![Painel com dados simulados](docs/painel.png) |

> Nome da atendente e da loja vêm das variáveis `NOME_PRODUTO` e `NOME_LOJA` e aparecem na
> API, no chat, no painel e no prompt do LLM. A mascote e o banner são SVG próprios gerados por
> `scripts/gerar_banner.py`.

## Por que uma coruja?

A coruja caça pela audição, captando sons mínimos. A Suindara faz o mesmo com cada
mensagem: percebe os sinais de interesse, orçamento, urgência e intenção de compra. Ela enxerga
no escuro e fica acordada de noite; a Suindara responde a qualquer hora, sem fila. A coruja
gira a cabeça e vê tudo ao redor; o painel mostra todas as conversas e separa os leads por
temperatura. E o voo dela é silencioso: a Suindara atende sem insistir e, quando o lead fica
quente, passa para o vendedor na hora certa.

## Visão geral

Loja pequena perde venda por demora: o cliente pergunta preço, frete ou parcelamento fora do
horário e compra no concorrente. E quem atende gasta boa parte do dia repetindo as mesmas
respostas. Este projeto responde na hora as perguntas que já têm resposta na base da loja,
entrega para a equipe as conversas que precisam de gente, e separa os clientes prontos para
comprar dos que estão só pesquisando.

### Valor para o negócio

| O que a loja ganha | Como o projeto entrega | Onde medir |
|---|---|---|
| Resposta imediata, 24 horas | Respostas em milissegundos a partir do catálogo e das políticas | Painel: tempo médio da 1ª resposta |
| Menos carga na equipe | Dúvidas repetidas (frete, troca, Pix, estoque) resolvidas sem humano | Painel: % resolvidas sem humano |
| Sem resposta errada sobre preço | A Suindara só usa o contexto recuperado; preço fora do catálogo é bloqueado | Testes e avaliação do RAG |
| Atendente entra quando importa | Pedido de atendente, reclamação grave (Procon, cobrança em dobro) e pergunta fora da base vão para humano | Campo `escalar_humano` |
| Vendedor foca em quem vai comprar | Nota 0–100 e temperatura do lead; lead quente avisado e enviado ao CRM | Painel: leads por temperatura, `GET /leads?temperatura=quente` |
| Saber o que o cliente procura | Produtos e políticas mais consultados | Painel: temas mais consultados |

> **Os números das capturas são de simulação.** O painel é populado por
> `python -m atendimento.simular`, que gera conversas sintéticas a partir de roteiros. Eles
> mostram como o painel funciona, não resultados de uma loja real. O próprio painel exibe esse
> aviso quando há conversas simuladas.

## O que o projeto demonstra

- **RAG em PostgreSQL + pgvector** com busca híbrida (vetor + texto, Reciprocal Rank Fusion) e fontes citadas.
- **Guardrails:** passa para humano em pedido de atendente, reclamação grave e baixa confiança; preço fora do catálogo é bloqueado.
- **Qualificação de lead explicável:** nota fixa de 0 a 100 e temperatura, com envio opcional ao HubSpot.
- **Roda sem chave:** LLM e embeddings opcionais, com plano B por regras (é o modo do CI).
- **Avaliação do RAG** com 31 perguntas, medida a cada execução do CI.

## Arquitetura

```mermaid
flowchart LR
    C["Cliente<br/>(chat web)"] -- "POST /conversas/{id}/mensagens" --> API
    subgraph API["API FastAPI"]
        B["Busca híbrida<br/>vetor + texto"] --> G{"Guardrails"}
        G -- "pode responder" --> R["Resposta<br/>LLM ou modelo de texto"]
        G -- "atendente, reclamação,<br/>baixa confiança" --> H["Passa para humano"]
        R --> L["Qualificação do lead<br/>nota e temperatura"]
        H --> L
    end
    B <--> PG[("PostgreSQL + pgvector<br/>trechos, conversas,<br/>mensagens, leads")]
    L --> PG
    R -. "opcional" .-> LLM["LLM compatível<br/>com OpenAI"]
    L -. "lead quente, opcional" .-> HS["HubSpot<br/>(contatos v3)"]
    I["python -m atendimento.ingestao<br/>catálogo + políticas"] --> PG
    P["Painel Streamlit"] -- "GET /metricas, /leads" --> API
```

| Parte | Arquivo | Papel |
|---|---|---|
| Base de conhecimento | `dados/catalogo.csv`, `dados/politicas/*.md` | 40 produtos e 6 políticas fictícias (CDC, garantia, frete, pagamento, LGPD, atendimento) |
| Ingestão | `atendimento/ingestao.py` | Quebra em trechos (1 produto ou 1 seção de política), gera embeddings, grava no pgvector |
| Embeddings | `atendimento/embeddings.py` | API `/v1/embeddings` (ex.: Ollama `nomic-embed-text`) ou embedding local determinístico |
| Busca | `atendimento/busca.py` | Similaridade de vetor + busca textual do Postgres, combinadas por Reciprocal Rank Fusion |
| Resposta e guardrails | `atendimento/resposta.py` | Decide se escala, chama o LLM e cai para o modelo de texto se ele falhar ou inventar preço |
| Lead | `atendimento/lead.py` | Extrai dados (LLM com Pydantic ou regras) e calcula nota e temperatura |
| CRM | `atendimento/crm.py` | Envia lead quente ao HubSpot se houver `HUBSPOT_TOKEN` |
| Fluxo e métricas | `atendimento/conversa.py` | Liga tudo, grava mensagens com tempo de resposta e calcula as métricas |
| API e chat | `atendimento/api.py`, `atendimento/static/chat.html` | Rotas REST e página de chat para demonstração |
| Mascote | `scripts/gerar_banner.py`, `atendimento/static/suindara.svg` | Desenho da Suindara (SVG), usado no banner, no chat e no painel |
| Painel | `painel/app.py` | Métricas de negócio em Streamlit |
| Avaliação | `avaliacao/perguntas.yaml`, `atendimento/avaliar.py` | Mede a recuperação e o escalonamento |
| Simulação | `atendimento/simular.py` | Conversas sintéticas para o painel |

### API

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/` | Página de chat para demonstração |
| `GET` | `/saude` | Saúde, trechos na base e modos ativos (LLM, embedding, CRM) |
| `POST` | `/conversas` | Cria uma conversa |
| `POST` | `/conversas/{id}/mensagens` | Recebe a mensagem e devolve resposta, fontes, `escalar_humano` e o lead |
| `GET` | `/leads?temperatura=quente` | Leads por nota, com filtro opcional |
| `GET` | `/metricas` | Tempo da 1ª resposta, % sem humano, leads por temperatura, temas, conversas recentes |

### Qualificação do lead

A cada mensagem o lead é atualizado (o que o cliente já disse fica). A nota é uma soma fixa:

| Sinal | Pontos |
|---|---|
| Interesse identificado (categoria) | 20 |
| Contato informado pelo cliente | 20 |
| Intenção de compra alta / média | 20 / 10 |
| Urgência alta / média | 20 / 10 |
| Orçamento informado | 15 |
| Nome | 5 |

**Quente** a partir de 70, **morno** de 40 a 69, **frio** abaixo de 40. Quando o lead fica
quente, a resposta avisa que um vendedor vai continuar e, com HubSpot configurado, ele é
enviado ao CRM.

## Demonstração pública

A Suindara roda no **plano grátis do Render** ([`render.yaml`](render.yaml) + [`Dockerfile`](Dockerfile)), com o banco
**PostgreSQL + pgvector no Neon** (também grátis). Em Render, **New → Blueprint** e escolher este repositório. Só duas
coisas são coladas à mão, no painel do Render e nunca no código: a connection string do Neon (`DATABASE_URL`) e a chave
do LLM (`LLM_API_KEY`). No primeiro start, a API cria as tabelas e carrega o catálogo e as políticas sozinha.

> O serviço grátis dorme depois de 15 min sem visitas: **a primeira abertura pode levar cerca de 1 minuto.**

Para a cota grátis do LLM não acabar, a demonstração tem limites (em [`atendimento/limite.py`](atendimento/limite.py)):

| Limite | Padrão | Variável |
|---|---|---|
| Mensagens por dia que a demo pode gastar | 200 | `COTA_DIARIA` |
| Fatia por visitante (por IP, por dia) | 5% da cota | `LIMITE_SESSAO_PCT` |
| Teto do projeto por dia | 80% da cota | `TETO_DIARIO_PCT` |
| Tamanho da mensagem / da resposta | 500 caracteres / 800 tokens | fixos |

Passou do limite, a Suindara avisa (com a coruja dormindo) e continua respondendo pelo modelo de texto, sem gastar nada.

**Custo:** US$ 0. Render free, Neon free e Groq no plano gratuito; sem chave, tudo roda no modo de regras.

## Como rodar

Requisito: Docker com Docker Compose.

```bash
git clone https://github.com/LucasPaton/suindara-atendimento-leads.git
cd suindara-atendimento-leads
docker compose up -d --build --wait
docker compose exec api python -m atendimento.ingestao      # carrega catálogo e políticas
docker compose exec api python -m atendimento.simular       # opcional: conversas sintéticas
```

- Chat de demonstração: <http://localhost:8000>
- Painel: <http://localhost:8501>
- Documentação da API: <http://localhost:8000/docs>

Teste de ponta a ponta: `./scripts/teste_ponta_a_ponta.sh` (precisa de `jq`) ou, no Windows,
`.\scripts\teste_ponta_a_ponta.ps1`.

Pelo terminal:

```bash
curl -X POST http://localhost:8000/conversas
curl -X POST http://localhost:8000/conversas/1/mensagens \
  -H 'Content-Type: application/json' -d '{"texto": "Vocês têm SSD NVMe de 1 TB?"}'
```

```json
{
  "conversa_id": 1,
  "resposta": "Encontrei estas opções no catálogo:\n- SSD NVMe 1 TB: R$ 449,00, 12 em estoque, garantia de 60 meses\n- ...",
  "origem": "regras",
  "fontes": ["P026", "P003", "P027"],
  "escalar_humano": false,
  "motivo_escalonamento": null,
  "tempo_resposta_ms": 41,
  "lead": {"interesse": "armazenamento", "intencao_compra": null, "nota": 20, "temperatura": "frio", "...": "..."}
}
```

### Usando um LLM e embeddings de verdade

Copie `.env.example` para `.env`. Exemplo grátis com [Ollama](https://ollama.com) na sua
máquina (`ollama pull llama3.2` e `ollama pull nomic-embed-text`):

```env
LLM_BASE_URL=http://host.docker.internal:11434/v1
LLM_MODEL=llama3.2
EMBEDDING_BASE_URL=http://host.docker.internal:11434/v1
EMBEDDING_MODEL=nomic-embed-text
EMBEDDING_DIM=768
```

Ao trocar o embedding, recrie o banco (`docker compose down -v`), suba de novo, rode a
ingestão e recalibre `LIMIAR_SIMILARIDADE` com a avaliação. O campo `origem` mostra se a
resposta veio do `llm` ou das `regras`, e `GET /saude` mostra os modos ativos.

### HubSpot (opcional)

Com `HUBSPOT_TOKEN` (app privado do plano grátis, escopo `crm.objects.contacts.write`), o lead
que fica quente e deixou contato vira um contato no HubSpot. Sem token, fica só no banco.

## Testes e CI

- `pytest`: regras de extração, nota e temperatura do lead; guardrails; LLM válido, inválido,
  fora do ar e com preço inventado (transporte HTTP simulado); embeddings; HubSpot simulado
  (nunca é chamado no CI); e a API com PostgreSQL + pgvector de verdade.
- CI no GitHub Actions: ruff, pytest com Postgres como serviço, e um job de ponta a ponta que
  sobe o Docker Compose, roda a ingestão, conversa com a API (produto, política, lead quente,
  pedido de atendente, pergunta fora do escopo), roda a avaliação, gera as conversas sintéticas
  e tira as capturas de tela do chat e do painel com Playwright.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q          # os testes de API pulam se não houver Postgres em DATABASE_URL
```

### Avaliação do RAG

`python -m atendimento.avaliar` roda 31 perguntas de `avaliacao/perguntas.yaml` (produtos,
políticas, pedidos de atendente, reclamações e perguntas fora do escopo) e mede se a fonte
esperada aparece entre os 3 primeiros trechos e se a decisão de escalar está certa. Resultado
no CI, **modo sem LLM e com embedding local**, limiar de similaridade 0,2:

| Métrica | Resultado |
|---|---|
| Fonte esperada entre os 3 primeiros trechos | **100%** (26 perguntas com fonte) |
| Decisão de escalar para humano correta | **97%** (30 de 31 perguntas) |

O erro foi "Tem laptop barato para minha filha estudar?": a busca textual trouxe o produto
certo para o top-3, mas a similaridade de vetor ficou em 0,18 e a conversa foi para um humano.
É a limitação esperada do embedding local com sinônimo ("laptop" não lembra "notebook") e
uma falha do lado seguro. Com um modelo de embedding de verdade essa pergunta tende a acertar,
mas o limiar precisa ser recalibrado. São 31 perguntas escritas junto com a base, então o
número mede regressão, não qualidade em produção. A tabela completa fica no resumo de cada
execução do CI.

## Decisões técnicas

- **Roda sem chave.** LLM e embeddings são opcionais; o plano B (embedding local e resposta
  por modelo de texto) é o que roda no CI, então o projeto nunca depende de um serviço pago.
- **IA com reserva, como no [TriagIA](https://github.com/LucasPaton/triagia-chamados-n8n).**
  Erro de rede, tempo esgotado, resposta vazia ou JSON inválido do LLM caem para regras, e o
  campo `origem` registra qual caminho respondeu.
- **Guardrail contra preço inventado.** Todo valor em R$ citado pelo LLM precisa existir no
  contexto recuperado; senão a resposta é descartada.
- **Tudo no Postgres.** Vetores (pgvector), busca textual, conversas e leads no mesmo banco:
  um serviço a menos e consultas de métricas em SQL simples.
- **Nota explicável.** O LLM só extrai campos; a nota é uma regra fixa e testada que o
  comercial entende.
- **Sem framework de agente.** Chamadas HTTP diretas com `httpx` e validação com Pydantic.

Mais detalhes e limitações em [docs/design.md](docs/design.md).

## Limitações e próximos passos

As limitações estão em [docs/design.md](docs/design.md).

- Ligar o atendimento ao WhatsApp (API oficial ou n8n) em vez do chat web.
- Consulta estruturada ao catálogo para perguntas como "qual o notebook mais barato?".
- Painel com filtro por período e comparação antes/depois quando houver dados reais.

## Autor

Lucas Paton — [LinkedIn](https://www.linkedin.com/in/lucas-paton-120620268) · [GitHub](https://github.com/LucasPaton)
