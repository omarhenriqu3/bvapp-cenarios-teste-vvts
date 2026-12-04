# Decisões didáticas do BVapp

A [versão 1.0 dos requisitos](requisitos-v1.md) define as regras usadas no protótipo. O ZIP do professor fornece o padrão de automação e os wireframes do caso «Manter produtos». As telas deste projeto seguem os requisitos do BVapp e mantêm os IDs Django usados pelos testes funcionais.

## Regras adotadas para a demonstração

| Tema | Regra |
|---|---|
| Fatura de exemplo | Ao abrir «Cadastrar fatura», o sistema usa a primeira usina cadastrada em ordem alfabética e sugere o mês já encerrado mais recente que estiver livre para ela. A ficha vem com 950 kWh injetados, 320 kWh consumidos, 120 kWh em créditos e R$ 185,50. Todos os campos continuam editáveis. A gravação acontece ao clicar em «Salvar». |
| Inversor ativo | A fonte informa `active: true`. Inversores inativos ou sem classificação ficam fora do ciclo. |
| Medição | Resposta ausente, inválida ou atribuída a outro inversor gera tentativa com falha. Os outros inversores continuam no mesmo ciclo. |
| Retentativas | O timeout de coleta é de 30 segundos. Na demonstração, o sistema faz até 2 novas tentativas, com intervalo de 60 segundos. Quantidade e intervalo são decisões configuráveis enquanto faltar o texto da RF-4.1.03. |
| Consulta | O histórico filtra pelo identificador do inversor. Antes da primeira leitura válida, aparece «Nenhum registro encontrado». As leituras já salvas continuam visíveis. |
| Correção e exclusão de fatura | Corrigir usa a edição da fatura existente. A exclusão lógica retira a fatura do histórico padrão e conserva a chave usina e período no arquivo JSON. |
| Eventos | Uma ocorrência incompleta fica fora da lista e gera diagnóstico. A mesma ocorrência permanece como um único registro após nova coleta. A janela de duplicidade é inferior a 60 segundos. |
| Sondagem | O protótipo usa o mesmo timeout de 30 segundos para a sondagem HTTP. Uma falha é registrada e a próxima sondagem acontece no próximo ciclo. |

O coletor aceita `BVAPP_SOURCE_TIMEOUT`, `BVAPP_RETRY_INTERVAL` e `BVAPP_RETRIES`. Registros antigos foram preservados. Leituras anteriores aparecem em «Leitura de versão anterior» e eventos históricos sem severidade mantêm esse campo vazio.

## Fonte dos inversores

| Recurso | Resposta |
|---|---|
| `GET /inverters` | Inventário com `code`, `plant`, `active` e `now` opcional |
| `GET /inverters/<code>/reading` | Objeto com `power` (kW), `energy` (kWh) e `code` opcional. Quando informado, o código deve coincidir com o inversor consultado. |
| `GET /inverters/<code>/probe` | Objeto com `online` para a validação prévia |
| `GET /inverters/<code>/events` | Lista com `occurred_at` (ISO 8601 com fuso), `kind` (`alarme`, `falha`, `aviso`), `description` e `severity` (`Informação`, `Alerta`, `Crítico`) |
| `POST /fixtures` | Configuração das amostras no simulador local para os testes |

A automação usa o coletor e o frontend reais, com persistência, e controla o relógio do simulador para verificar intervalos de 15 minutos. O tempo de consulta em UC005 e de salvamento em UC006 é medido em tempo real. A integração com equipamentos físicos depende de uma fonte compatível.
