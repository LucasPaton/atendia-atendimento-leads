# Decisões de projeto e limitações

## Decisões

- **Funciona sem chave.** LLM e embeddings são opcionais e seguem o padrão da API da OpenAI
  (Ollama, Groq, OpenAI...). Sem eles, a busca usa um embedding local determinístico e a
  resposta é montada por modelo de texto com os dados dos trechos. O CI roda nesse modo.
- **RAG no PostgreSQL.** Vetores no pgvector e busca textual nativa do Postgres no mesmo
  banco das conversas e leads: um serviço a menos para operar. As duas buscas são
  combinadas por Reciprocal Rank Fusion, simples e sem pesos para calibrar.
- **Trecho = unidade de negócio.** Cada produto do catálogo é um trecho e cada seção de
  política é outro. A resposta cita os ids (`P026`, `garantia#2`), o que facilita auditar.
- **Guardrails antes do LLM.** Pedido de atendente, reclamação grave e similaridade baixa
  escalam para humano sem nem chamar o modelo. Depois da geração, todo preço citado pelo
  LLM precisa existir no contexto; se não existir, a resposta é descartada e vale o plano B.
- **Nota de lead por regra explícita.** O LLM (ou as regras) só extrai os campos; a nota de
  0 a 100 e a temperatura são uma soma fixa e testada, fácil de explicar para o comercial.
- **Contato só se o cliente deu.** Na extração por LLM, um contato que não aparece no texto
  do cliente é descartado.
- **CRM desacoplado.** Sem `HUBSPOT_TOKEN` o lead fica só no banco. Falha no HubSpot é
  registrada no log e nunca derruba o atendimento.
- **Persona centralizada.** O nome da atendente (Suindara) e o da loja vêm de `NOME_PRODUTO`
  e `NOME_LOJA` (`atendimento/config.py`) e entram no chat, no painel e no prompt do LLM;
  pacotes e tabelas usam nomes genéricos.

## Limitações conhecidas

- O embedding local não entende sinônimos ("note" e "laptop" só batem por palavra
  parecida). Com `nomic-embed-text` a busca melhora, mas o limiar precisa ser recalibrado
  com `python -m atendimento.avaliar`.
- Trocar o modelo de embedding exige recriar a tabela (a dimensão é fixa) e rodar a
  ingestão de novo.
- Perguntas que dependem de ordenar o catálogo ("qual o notebook mais barato?") não são
  bem atendidas por busca semântica; precisariam de uma consulta estruturada.
- A extração de lead olha cada mensagem isolada e junta com o que já se sabia; não
  entende correções ("na verdade meu orçamento é menor") além de sobrescrever o valor.
- As listas de palavras dos guardrails são curtas e em português; ironia e reclamação
  sem palavra-chave passam.
- Sem autenticação na API e sem limite de requisições: é uma demonstração.
- As métricas do painel vêm de conversas sintéticas (`atendimento.simular`).
