#!/usr/bin/env bash
# Sobe o compose, ingere a base e conversa com a API de verdade, conferindo cada resposta.
set -euo pipefail
API=${API:-http://localhost:8000}

docker compose up -d --build --wait
docker compose exec -T api python -m atendimento.ingestao

nova_conversa() { curl -fsS -X POST "$API/conversas" | jq -r .id; }
enviar() {
  curl -fsS -X POST "$API/conversas/$1/mensagens" -H 'Content-Type: application/json' \
    -d "$(jq -n --arg t "$2" '{texto: $t}')"
}
conferir() {  # conferir "<descrição>" "<filtro jq que deve dar true>" "<json>"
  if [[ "$(jq -r "$2" <<<"$3")" != "true" ]]; then
    echo "FALHOU: $1"; jq . <<<"$3"; exit 1
  fi
  echo "ok: $1"
}

c=$(nova_conversa)
r=$(enviar "$c" "Vocês têm SSD NVMe de 1 TB?")
conferir "produto certo como fonte" '.fontes | index("P026") != null' "$r"
conferir "preço do catálogo na resposta" '.resposta | contains("R$ 449,00")' "$r"
conferir "sem escalonamento" '.escalar_humano == false' "$r"
conferir "interesse do lead" '.lead.interesse == "armazenamento"' "$r"

r=$(enviar "$c" "Meu orçamento é até R$ 500, preciso para amanhã")
r=$(enviar "$c" "Quero comprar, me chamo Ana e meu e-mail é ana@cliente.test")
conferir "lead quente com contato" '.lead.temperatura == "quente" and .lead.contato == "ana@cliente.test"' "$r"
conferir "lead quente segue para vendedor" '.escalar_humano == false and (.resposta | contains("vendedor"))' "$r"
conferir "lead aparece em /leads" "true" \
  "$(curl -fsS "$API/leads?temperatura=quente" | jq --argjson id "$c" 'any(.conversa_id == $id)')"

r=$(enviar "$(nova_conversa)" "Qual o prazo de entrega para o Nordeste?")
conferir "política de frete como fonte" '.fontes | any(startswith("frete-e-prazos#"))' "$r"

r=$(enviar "$(nova_conversa)" "Quero falar com um atendente")
conferir "pedido de humano escala" '.escalar_humano == true and .motivo_escalonamento == "pedido_do_cliente"' "$r"

r=$(enviar "$(nova_conversa)" "Qual a previsão do tempo para amanhã em Curitiba?")
conferir "fora do escopo escala" '.escalar_humano == true and .motivo_escalonamento == "baixa_confianca"' "$r"

conferir "métricas calculadas" '.total_conversas >= 4 and .pct_resolvido_sem_humano > 0' \
  "$(curl -fsS "$API/metricas")"
echo "Ponta a ponta OK"
