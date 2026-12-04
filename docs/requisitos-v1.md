# Requisitos de software · BVapp 1.0

12 de novembro de 2026 · Omar Henrique

## Usuários

Gestor, Tesoureiro, Operador de Usina e Técnico de Manutenção são usuários do sistema. As rotinas de coleta agendada são executadas pelo sistema sem usuário associado.

## RFXX23817 · Coleta automática de dados dos inversores

Coletar automaticamente, a cada 15 minutos, potência e energia gerada de todos os inversores ativos. Registrar data e hora com precisão de um segundo e fuso UTC−03:00, associadas ao inversor. Disponibilizar os dados para consulta em até um minuto após o fim do ciclo.

Se a coleta de um inversor não for concluída em 30 segundos, registrar a falha e reagendar conforme RF-4.1.03. Quando as tentativas acabarem, marcar o inversor como offline e exibir a falha no dashboard (23842) e na listagem de eventos (23884). A indisponibilidade de um inversor não deve interromper a coleta dos demais.

## RFXX23849 · Cadastro manual de injeção de energia mensal

Permitir ao Tesoureiro registrar o mês/ano, a usina, energia injetada, energia consumida, créditos de energia (kWh) e valor da fatura (R$). Todos esses campos são obrigatórios. O anexo é opcional e aceita PDF. Campos numéricos aceitam valores a partir de zero, com até duas casas decimais.

Impedir mais de uma fatura para a mesma usina e mês/ano. Exibir a fatura salva no histórico de injeção mensal (23851) em até cinco segundos.

## RFXX23879 · Coleta automática de eventos dos inversores

Capturar eventos a cada 15 minutos. Registrar identificação do inversor, usina, data e hora de ocorrência, tipo (alarme, falha ou aviso), descrição e severidade (Informação, Alerta ou Crítico). Descartar eventos com o mesmo inversor, tipo e descrição separados por menos de um minuto. Manter as demais ocorrências.

Validar a comunicação antes da coleta. Quando a validação falhar, não iniciar a coleta desse inversor e registrar a falha, com inversor, data e hora e motivo, na listagem de eventos (23884).
