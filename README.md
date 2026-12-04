# Support Eval API

**EU FAÇO ACONTECER.** Aqui, uma resposta de atendimento vira um caso de teste reproduzível.

Uma API em Python e FastAPI para conferir regras explícitas nas respostas de uma IA de atendimento: informações obrigatórias, termos proibidos e menção de encaminhamento humano. Também resume latências e estima custos a partir dos valores fornecidos pelo chamador.

Projeto de estudo e portfólio em engenharia de IA. Os exemplos são inteiramente fictícios e não contêm conversas de clientes, marcas ou dados internos de empresas. O desenvolvimento teve assistência de IA.

## O problema

Depois de mudar um prompt, como perceber que o bot parou de informar um prazo ou voltou a prometer um resultado que não deveria? Este projeto transforma essas expectativas em verificações simples, explicáveis e repetíveis. Pode ser chamado depois de uma etapa de geração em um fluxo de atendimento, incluindo um HTTP Request do n8n ou uma coleção do Postman.

## Rodar localmente

Requer Python 3.12. Os comandos abaixo usam um terminal Linux/macOS:

```bash
git clone https://github.com/thiaguinbn/support-eval-api.git
cd support-eval-api
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -v
uvicorn main:app --host 127.0.0.1 --port 8000
```

No PowerShell, ative com `.venv\Scripts\Activate.ps1`. A instalação foi validada pelo uso das mesmas versões de dependências no ambiente de desenvolvimento; versões transitivas não estão travadas. Enquanto o repositório for privado, o clone exige autenticação da conta autorizada.

Com o servidor aberto, visite http://127.0.0.1:8000/docs para testar a documentação interativa. Não é necessária chave de API de nenhum provedor.

```bash
curl -X POST http://127.0.0.1:8000/v1/evaluate \
  -H 'Content-Type: application/json' \
  -d '{"case_id":"prazo","response":"O prazo é de 5 dias úteis.","policy":{"required_terms":["5 dias úteis"],"forbidden_terms":["garantido"]}}'

curl -X POST http://127.0.0.1:8000/v1/evaluate/batch \
  -H 'Content-Type: application/json' \
  --data-binary @examples.json
```

| Rota | Função |
| --- | --- |
| `GET /health` | Confere se a API responde |
| `POST /v1/evaluate` | Avalia uma resposta |
| `POST /v1/evaluate/batch` | Avalia de 1 a 100 casos, com IDs únicos |
| `GET /docs` | Interface OpenAPI para experimentação |

## Como a avaliação funciona

- `required_terms`: todos os termos precisam aparecer.
- `forbidden_terms`: nenhum dos termos pode aparecer.
- `require_handoff`: exige uma das expressões de `handoff_terms`, configuráveis por caso.
- A comparação ignora caixa, acentos e espaços repetidos. Bordas de palavras evitam corresponder `ação` dentro de `promoção`. Termos são literais, inclusive caracteres como `+`.
- Cada dimensão habilitada vale um ponto. `score` é a proporção de dimensões aprovadas, entre 0 e 1. `passed` exige que todas passem. Vários termos obrigatórios continuam sendo uma única dimensão.
- Pelo menos uma regra deve estar ativa; entradas inválidas retornam HTTP 422.

`score` mede aderência lexical às regras fornecidas. Não é probabilidade, qualidade geral, correção factual ou avaliação semântica. Por exemplo, `não vou encaminhar à equipe de atendimento` ainda contém uma expressão de encaminhamento e pode passar nessa dimensão. Sinônimos e paráfrases podem falhar. A ferramenta serve como camada de regressão e exige revisão humana para avaliar sentido e contexto.

## Métricas sem esconder dados ausentes

`latency_ms` é o tempo informado pelo chamador para a resposta original, não o tempo gasto pelo avaliador. p50 e p95 usam interpolação linear em `(n - 1) × percentil`, considerando apenas amostras presentes.

O custo usa `(input_tokens × input_usd_per_million + output_tokens × output_usd_per_million) / 1.000.000`. Tokens e tarifas são informados por caso, em USD. O projeto não conta tokens nem consulta preços de provedores. Custos são estimativas arredondadas a 10 casas decimais.

Dados ausentes ficam `null`, sem virarem zero. `latency_samples` e `cost_samples` mostram a cobertura; `known_total_cost_usd` soma somente os custos conhecidos. Valores negativos e não finitos são rejeitados.

## Lote de demonstração

```bash
python benchmark.py examples.json --output report.json
```

O script roda localmente, sem servidor e sem chamadas de rede. É um benchmark de regressão sobre casos fixos, não um teste de desempenho do servidor ou de um modelo. `benchmark-results.json` contém a saída efetivamente gerada para a base fictícia:

| Indicador | Resultado |
| --- | --- |
| Casos / aprovados / reprovados | 4 / 2 / 2 |
| Taxa de aprovação | 50% |
| Score médio | 0,625 |
| p50 / p95 das latências informadas | 1000 ms / 1180 ms |
| Cobertura de latência / custo | 3 de 4 / 2 de 4 |
| Soma dos custos conhecidos | USD 0,00045 |

As latências, quantidades de tokens e tarifas de `examples.json` são inventadas para demonstrar os cálculos. Não representam medições de um serviço real nem preços atuais de um provedor.

## Estrutura e validação

| Arquivo | Responsabilidade |
| --- | --- |
| `schemas.py` | Contratos Pydantic e validação de entrada |
| `evaluator.py` | Regras, custo e agregação sem dependência HTTP |
| `main.py` | Rotas FastAPI |
| `benchmark.py` | Execução de lotes via terminal |
| `examples.json` / `benchmark-results.json` | Dados fictícios e resultado reproduzível |
| `test_evaluator.py` / `test_api.py` | Regressões de regras, métricas e contratos HTTP |

Os **29 testes** passaram em Python 3.12, cobrindo regras, Unicode, bordas de palavras, metacaracteres, custos parciais, amostras zero/ausentes, percentis, validação e endpoints. Os testes HTTP usam transporte ASGI em memória.

## Container opcional

```bash
docker build -t support-eval-api .
docker run --rm -p 127.0.0.1:8000:8000 support-eval-api
```

O Dockerfile executa como usuário sem privilégios. O container foi preparado, mas não foi construído nem executado nesta entrega. A aplicação é uma demonstração local: não inclui autenticação, persistência, rate limiting ou integração com Langfuse. Não envie conversas sensíveis nem exponha diretamente na internet sem implementar os controles necessários.

## Próximos experimentos

Comparar versões de prompt sobre o mesmo lote, adicionar revisão semântica separada das regras e exportar resultados para uma ferramenta de observabilidade. Esses itens são ideias de evolução, não funcionalidades já implementadas.

Referências: [FastAPI](https://fastapi.tiangolo.com/), [validadores Pydantic](https://docs.pydantic.dev/latest/concepts/validators/), [HTTPX ASGITransport](https://www.python-httpx.org/advanced/transports/#asgi-transport).
