# Dúvidas para os stakeholders

| Código | Requisito | Dúvida | Cenários afetados |
|---|---|---|---|
| D01 | 23817 / 24962 | O que define inversor ativo e quais grandezas são coletadas por ciclo? | UC001 |
| D02 | 23817 / 24963 | Qual precisão e fuso horário devem ser usados para validar o timestamp? | UC002 |
| D03 | 23817 / 24965 | Qual timeout, número de tentativas e intervalo definidos em RF-4.1.03? | UC003 |
| D04 | 23817 / 24965 | O que ocorre e onde a falha fica visível quando as tentativas se esgotam? | UC003 |
| D05 | 23817 / 24966 | Qual condição objetiva caracteriza um inversor como indisponível? | UC004 |
| D06 | 23817 / 28851 | “Análise” é parte desta feature? Confirmar remoção do termo ou referência a consulta histórica. | UC002 |
| D07 | 23849 / 25769-25770 | Quais campos são obrigatórios e quais regras de tipo, unidade e faixa são válidas? Usina e PDF fazem parte do cadastro e são obrigatórios? Como o erro é apresentado? | UC006, UC007 |
| D08 | 23849 / 25771 | Fatura excluída logicamente impede novo cadastro? O que significa “substituída” e qual retorno ocorre ao tentar duplicar? | UC008 |
| D09 | 23849 / 25773 | Qual prazo mensurável define “imediatamente” e qual consulta histórica deve mostrar a fatura? | UC006 |
| D10 | 23879 / 24841 | A captura de eventos é periódica (qual intervalo) ou disparada pelo inversor? | UC010 |
| D11 | 23879 / 24842 | Quais tipos e níveis de severidade existem? Severidade integra o registro do evento? | UC010 |
| D12 | 23879 / 24843 | Quais campos definem duplicidade e qual janela temporal distingue ocorrências? | UC011 |
| D13 | 23879 / 28867-28868 | Como validar comunicação e timeout? O que ocorre se a validação falhar? Quais dados são registrados e onde a falha pode ser consultada? | UC012 |
| D14 | 23879 / 24841 e 28869 | CA 28869 sobrepõe o registro automático de CA 24841; confirmar se devem ser unidos ou mantidos separados. | UC010 |

## Atualização após os requisitos 1.0

| Código | Situação |
|---|---|
| D01 | Potência e energia gerada definidas. Critério de classificação como ativo e comportamento sem inversores ativos ainda em aberto. |
| D02 | UTC−03:00 e precisão de um segundo definidos. Tratamento de associação inconclusiva ainda em aberto. |
| D03 | Timeout de 30 segundos definido. Quantidade e intervalo de novas tentativas aguardam a RF-4.1.03. |
| D04 | Offline e consulta da falha no dashboard e na listagem de eventos definidos. |
| D05 | Continuidade da coleta exigida. Classificação oficial da indisponibilidade e detalhes para múltiplos casos simultâneos ainda em aberto. |
| D06 | Consulta disponível. Escopo de análise ainda em aberto. |
| D07 | Campos obrigatórios, unidades, formato numérico e PDF opcional definidos. |
| D08 | Unicidade por usina e período confirmada. Exclusão lógica e estado «substituída» ainda requerem esclarecimento. |
| D09 | Histórico em até cinco segundos após salvar. |
| D10 | Captura periódica a cada 15 minutos. |
| D11 | Tipos e severidades definidos. Tratamento de dados incompletos ainda em aberto. |
| D12 | Identidade por inversor, tipo e descrição com janela inferior a um minuto. |
| D13 | Falha na validação impede a coleta. O registro contém inversor, momento e motivo e fica na listagem de eventos. O timeout próprio da sondagem ainda está em aberto. |
| D14 | Captura, campos e persistência mantêm rastreabilidade nos CAs originais. Decisão de unificar os critérios ainda em aberto. |
| UC005 A2 | Comportamento esperado em consulta antes da conclusão do ciclo segue em aberto. |

## Decisões para a demonstração

As [regras didáticas](decisoes_didaticas.md) fornecem os resultados esperados para os cenários que estavam em aberto. A classificação de inversores vem do inventário; a análise usa a consulta histórica; a correção de fatura é uma edição; um evento incompleto gera diagnóstico. Os CAs de captura e persistência continuam rastreáveis. A quantidade e o intervalo oficiais de retentativas ainda dependem da RF-4.1.03.
