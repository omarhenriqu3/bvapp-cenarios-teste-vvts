# Decisões didáticas do BVapp

A [versão 1.0 dos requisitos](requisitos-v1.md) define as regras usadas no protótipo. O ZIP do professor fornece o padrão de automação e os wireframes do caso «Manter produtos». As telas deste projeto seguem os requisitos do BVapp e mantêm os IDs Django usados pelos testes funcionais.

- Na demonstração, a fonte informa se um inversor está ativo. O dashboard apresenta o estado offline e a falha de coleta quando as novas tentativas terminam.
- O timeout de coleta é de 30 segundos por padrão. O intervalo de 60 segundos e o limite de até 2 novas tentativas continuam como configuração didática até o recebimento da RF-4.1.03. O coletor aceita `BVAPP_SOURCE_TIMEOUT`, `BVAPP_RETRY_INTERVAL` e `BVAPP_RETRIES`.
- A unicidade de faturas permanece protegida no banco por usina e período, inclusive após exclusão lógica. O comportamento de recadastro após exclusão ainda requer confirmação.
- A janela de duplicidade compara a ocorrência recebida com eventos já mantidos para o mesmo inversor, tipo e descrição. Uma diferença de exatamente 60 segundos é aceita.
- Registros do ZIP anterior são preservados pela migração. Leituras anteriores continuam disponíveis na coluna «Leitura de versão anterior». Eventos históricos sem severidade seguem com esse campo vazio.

## Fonte dos inversores

| Recurso | Resposta |
|---|---|
| `GET /inverters` | Inventário com `code`, `plant`, `active` e `now` opcional |
| `GET /inverters/<code>/reading` | Objeto com `power` (kW) e `energy` (kWh) |
| `GET /inverters/<code>/probe` | Objeto com `online` para a validação prévia |
| `GET /inverters/<code>/events` | Lista com `occurred_at` (ISO 8601 com fuso), `kind` (`alarme`, `falha`, `aviso`), `description` e `severity` (`Informação`, `Alerta`, `Crítico`) |
| `POST /fixtures` | Configuração das amostras no simulador local para os testes |

A automação usa o coletor e o frontend reais, com persistência, e controla o relógio do simulador para verificar intervalos de 15 minutos. O tempo de consulta em UC005 e de salvamento em UC006 é medido em tempo real. A integração com equipamentos físicos depende de uma fonte compatível.
