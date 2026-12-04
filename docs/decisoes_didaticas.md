# Decisões didáticas do BVapp

O ZIP do professor fornece o padrão de automação e os wireframes de **Manter produtos**. As telas do BVapp foram definidas a partir dos cenários, do backlog e da planilha de walkthrough. A implementação e os testes usam IDs HTML previsíveis, com os campos Django na convenção `id_<campo>`.

| Dúvida original | Comportamento implementado no protótipo |
|---|---|
| D01 e D05 | A fonte informa a condição `active`. O coletor registra falhas de comunicação e segue para o próximo inversor. A medição didática é uma grandeza numérica. |
| D02 e D06 | Registra data e hora com fuso, exibe em UTC e permite consultar por identificador. |
| D03 e D04 | Timeout HTTP de 2 s, até 2 novas tentativas por leitura e intervalo de 60 s. Quando as tentativas se esgotam, a falha continua consultável e a coleta volta no próximo ciclo. O texto da RF-4.1.03 permanece pendente de confirmação. |
| D07 | Usina, mês/ano e quatro campos numéricos obrigatórios. Período em AAAA-MM, energia/créditos em kWh e valor em R$, com valores não negativos e duas casas decimais. O formulário didático dispensa PDF. |
| D08 | Uma chave protegida no SQLite por usina e período, inclusive após a exclusão lógica. O protótipo trabalha com faturas ativas e excluídas logicamente. |
| D09 | O cadastro redireciona para o histórico com o registro já disponível. |
| D10 e D11 | A fonte é consultada a cada 15 minutos para eventos. Registros exibem inversor, usina, hora de ocorrência, tipo e descrição. Tipo é texto da fonte. Itens malformados geram diagnóstico de tentativa. |
| D12 | A chave de ocorrência do protótipo usa inversor, timestamp, tipo e descrição. Datas/horas distintas preservam os dois registros. |
| D13 e D14 | Sondagem HTTP anterior à captura. Falhas permanecem na tabela de tentativas, com fase e detalhe. A captura, os campos registrados e a persistência mantêm rastreabilidade própria. |

O coletor recebe `BVAPP_SOURCE_TIMEOUT`, `BVAPP_RETRY_INTERVAL` e `BVAPP_RETRIES`. O intervalo regular de leituras permanece em 15 minutos. O simulador local oferece os seguintes recursos HTTP.

| Recurso | Resposta |
|---|---|
| `GET /inverters` | Inventário com `code`, `plant`, `active` e `now` opcional |
| `GET /inverters/<code>/reading` | Objeto com `value` ou resposta de indisponibilidade |
| `GET /inverters/<code>/probe` | Objeto com `online` para a validação prévia |
| `GET /inverters/<code>/events` | Lista de ocorrências com `occurred_at` (ISO 8601 com fuso), `kind` e `description` |
| `POST /fixtures` | Configuração das amostras no simulador local para os testes |

A automação testa o coletor e o frontend reais do projeto, consultando resultados persistidos via Selenium. O relógio controlado avança 15 minutos do domínio sem alongar a suíte. Em UC005 o tempo de disponibilidade usa relógio real e o instante de conclusão do ciclo persistido pelo coletor. A execução em usina física depende da especificação e da integração com a fonte real.

Os testes variam o mês/ano da fatura e identificam os inversores de cada execução com um sufixo exclusivo. A massa enviada à fonte ou digitada na tela serve também de referência nas asserções. Os alternativos sem critério verificável foram mantidos com o ID original e marcados com `unittest.skip` e o motivo.
