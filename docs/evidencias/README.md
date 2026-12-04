# Evidências de TDD

O primeiro commit importa o conteúdo do ZIP de cenários. Os commits seguintes registram a escrita dos testes, as execuções e as alterações feitas no sistema.

| Etapa | Revisão executada | Evidência |
|---|---|---|
| Escrita dos testes | `d9cbc6b` | 12 arquivos de caso de uso, runner Bash e fonte local de dados antes da implementação do BVapp |
| RED inicial | `d9cbc6b` | [Log Selenium](red-funcionais.log). 60 métodos descobertos, 22 ignorados por especificação em aberto e 41 falhas de asserção, incluindo subtestes, por elementos ausentes na base Django |
| Complemento antes de implementar | `7c5d348` | [RED de UC005 e UC006](red-uc005-uc006.log). 2 fluxos principais falham por formulário de login ausente |
| Implementação | `03ca4f9` | Aplicação Django, coletor, migrations e testes unitários |
| Ajuste de sincronização | `728176c` | Espera explícita pela troca de página nos filtros após as primeiras execuções no navegador |
| GREEN | `728176c` | [Chrome](green-funcionais.log) e [unittest](green-unitarios.log). 38 funcionais aprovados, 22 ignorados e 11 unitários aprovados |
| REFACTOR | `ee06fd0` | Reutilização do processamento dos formulários e da consulta de tentativas, com CSS compartilhado |
| Primeiro teste após refatoração | `ee06fd0` | [ChromeDriver](refactor-primeira-execucao-chrome.log). O driver retornou referências obsoletas durante trocas de documento |
| Reexecução após estabilizar as esperas | `2f6da77` | 38 funcionais aprovados e 22 ignorados em cada navegador. [Chrome](refactor-chrome.log) e [Firefox](refactor-firefox.log) |
| Intervalo em UC001 | `5717312` | Verificação adicional de ausência de coleta aos 14 min 59 s e nova coleta aos 15 min. [Chrome e Firefox](refactor-uc001-intervalo.log) |
| Reexecução unitária | `5717312` | 11 aprovados. [unittest](refactor-unitarios.log) |

As saídas mostram o commit executado e o código de retorno. O RED aponta os elementos que não existiam no frontend inicial. Nos dados de coleta, a fonte local fornece entradas e estados de comunicação controlados para o coletor. Os testes verificam a aplicação pelo navegador.

## Atualização para os requisitos 1.0

| Etapa | Revisão executada | Evidência |
|---|---|---|
| Testes dos critérios esclarecidos | `1bd612f` | Casos existentes de potência, energia, fuso, estado offline, PDF, severidade e duplicidade atualizados |
| RED | `1bd612f` | [Chrome](v1-red.log). Seis casos selecionados falharam no protótipo anterior |
| GREEN | `4bd0a49` | [Chrome](v1-green-chrome.log). 47 funcionais aprovados e 13 ignorados |
| REFACTOR e reexecução | `e838c5c` | [Chrome](v1-refactor-chrome.log), [Firefox](v1-refactor-firefox.log) e [unittest](v1-unitarios.log) |
| Limite de casas decimais | `8b1fc80` | [Caso UC007 nos dois navegadores](v1-uc007-decimais.log) |
| Timeout HTTP padrão | `8b1fc80` | [Coleta com duas respostas independentes](v1-timeout-http.log). O inversor rápido é registrado enquanto a outra resposta ainda está pendente |

Os logs originais permanecem acima para mostrar a evolução desde a especificação inicial. A única parte da política de novas tentativas parametrizada sem regra oficial é a quantidade e o intervalo de retentativas.

## Dados e regras de demonstração

| Etapa | Revisão executada | Evidência |
|---|---|---|
| Cenários de demonstração | `db2ace3` | Treze cenários passam a usar regras explícitas. UC006 também verifica o preenchimento automático e a sugestão de um mês livre. |
| RED | `db2ace3` | [Chrome](demo-red.log). A ficha ainda estava vazia, a fonte podia informar um inversor incorreto e o aviso de consulta vazia ainda não tinha identificação para o teste. |
| GREEN | `604fbad` | [Chrome](demo-green-chrome.log), [Firefox](demo-green-firefox.log) e [unittest](demo-unitarios.log). |

## Adequação do CRUD à entrega em JSON

| Etapa | Revisão executada | Evidência |
|---|---|---|
| Escrita dos testes | `eb3d0f8` | UC006 verifica o conteúdo do JSON depois de cadastrar, editar e excluir pela interface. A suíte unitária especifica persistência, consulta, edição, exclusão, concorrência e preservação de um arquivo inválido. |
| RED | `eb3d0f8` | [Selenium](json-red-funcional.log) registrou a ausência do JSON após salvar pela interface. [unittest](json-red-unitarios.log) registrou que o armazenamento JSON ainda precisava ser implementado. |
| GREEN | `7b8bd1e` | [21 funcionais do módulo de faturas](json-green-funcional.log) e [18 unitários](json-green-unitarios.log). |
| REFACTOR | `c983d8b` | Consulta da fatura ativa reaproveitada. As leituras usam a mesma trava das escritas para manter a troca do arquivo estável também no Windows. |
| Reexecução da suíte | `c983d8b` | [Chrome](json-refactor-chrome.log), [Firefox](json-refactor-firefox.log) e [unittest](json-refactor-unitarios.log). |
