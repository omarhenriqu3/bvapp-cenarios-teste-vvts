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
