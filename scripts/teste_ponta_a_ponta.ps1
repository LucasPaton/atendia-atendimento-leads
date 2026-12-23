# Versao PowerShell de teste_ponta_a_ponta.sh (nao precisa de jq).
# Sobe o compose, ingere a base e conversa com a API de verdade, conferindo cada resposta.
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$API = if ($env:API) { $env:API } else { 'http://localhost:8000' }

docker compose up -d --build --wait
if ($LASTEXITCODE -ne 0) { throw "docker compose up falhou" }
docker compose exec -T api python -m atendimento.ingestao
if ($LASTEXITCODE -ne 0) { throw "ingestao falhou" }

# O Windows PowerShell 5.1 decodifica respostas sem charset como Latin-1; lendo os bytes, os acentos chegam certos.
function Invoke-Api([string]$Metodo, [string]$Caminho, $Corpo) {
  $p = @{ Method = $Metodo; Uri = "$API$Caminho"; UseBasicParsing = $true }
  if ($null -ne $Corpo) {
    $p.Body = [Text.Encoding]::UTF8.GetBytes(($Corpo | ConvertTo-Json -Compress))
    $p.ContentType = 'application/json; charset=utf-8'
  }
  $resp = Invoke-WebRequest @p
  [Text.Encoding]::UTF8.GetString($resp.RawContentStream.ToArray()) | ConvertFrom-Json
}
function New-Conversa { (Invoke-Api Post '/conversas' $null).id }
function Send-Mensagem($Conversa, [string]$Texto) { Invoke-Api Post "/conversas/$Conversa/mensagens" @{ texto = $Texto } }
function Assert-Ok([string]$Descricao, [bool]$Condicao, $Resposta) {
  if (-not $Condicao) { Write-Host "FALHOU: $Descricao"; $Resposta | ConvertTo-Json -Depth 6; throw $Descricao }
  Write-Host "ok: $Descricao"
}

$c = New-Conversa
$r = Send-Mensagem $c "Voc$([char]0xEA)s t$([char]0xEA)m SSD NVMe de 1 TB?"
Assert-Ok 'produto certo como fonte' ($r.fontes -contains 'P026') $r
Assert-Ok 'preco do catalogo na resposta' ($r.resposta.Contains('R$ 449,00')) $r
Assert-Ok 'sem escalonamento' ($r.escalar_humano -eq $false) $r
Assert-Ok 'interesse do lead' ($r.lead.interesse -eq 'armazenamento') $r

$r = Send-Mensagem $c "Meu or$([char]0xE7)amento $([char]0xE9) at$([char]0xE9) R$ 500, preciso para amanh$([char]0xE3)"
$r = Send-Mensagem $c "Quero comprar, me chamo Ana e meu e-mail $([char]0xE9) ana@cliente.test"
Assert-Ok 'lead quente com contato' ($r.lead.temperatura -eq 'quente' -and $r.lead.contato -eq 'ana@cliente.test') $r
Assert-Ok 'lead quente segue para vendedor' ($r.escalar_humano -eq $false -and $r.resposta.Contains('vendedor')) $r
$leads = @(Invoke-Api Get '/leads?temperatura=quente' $null | ForEach-Object { $_ })
Assert-Ok 'lead aparece em /leads' ([bool]($leads | Where-Object { $_.conversa_id -eq $c })) $leads

$r = Send-Mensagem (New-Conversa) "Qual o prazo de entrega para o Nordeste?"
Assert-Ok 'politica de frete como fonte' ([bool]($r.fontes | Where-Object { $_.StartsWith('frete-e-prazos#') })) $r

$r = Send-Mensagem (New-Conversa) "Quero falar com um atendente"
Assert-Ok 'pedido de humano escala' ($r.escalar_humano -eq $true -and $r.motivo_escalonamento -eq 'pedido_do_cliente') $r

$r = Send-Mensagem (New-Conversa) "Qual a previs$([char]0xE3)o do tempo para amanh$([char]0xE3) em Curitiba?"
Assert-Ok 'fora do escopo escala' ($r.escalar_humano -eq $true -and $r.motivo_escalonamento -eq 'baixa_confianca') $r

$m = Invoke-Api Get '/metricas' $null
Assert-Ok 'metricas calculadas' ($m.total_conversas -ge 4 -and $m.pct_resolvido_sem_humano -gt 0) $m
Write-Host "Ponta a ponta OK"
