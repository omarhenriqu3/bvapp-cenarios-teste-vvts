# BVapp didático · requisitos 1.0

**Autor do trabalho** Omar Henrique

**Features** 23817 · Coleta automática de dados, 23849 · Cadastro manual de injeção mensal e 23879 · Coleta automática de eventos.

Aplicação Django com dashboard de inversores, medições de potência e energia, eventos com severidade e faturas de injeção mensal. O coletor registra medições e eventos a cada 15 minutos. A área de faturas permite consulta histórica, cadastro com PDF opcional, edição e exclusão lógica nos perfis correspondentes.

As quatro operações de faturas usam o arquivo local `faturas.json`, criado na primeira gravação. O SQLite embutido do Django mantém os usuários, as usinas e a telemetria.

## Executar a aplicação

É necessário Python 3.11+ e `uv`. No Windows, use Git Bash para o script `.sh`. O Django pode ser iniciado pelo PowerShell.

```bash
uv sync
uv run python manage.py migrate
export BVAPP_DEMO_PASSWORD='escolha-uma-senha-local'
uv run python manage.py preparar_demo
uv run python manage.py runserver 127.0.0.1:8000
```

No PowerShell, defina a senha com `$env:BVAPP_DEMO_PASSWORD = Read-Host 'Senha de demonstração'`, digite a senha quando for solicitada e continue com `preparar_demo`. Se a porta 8000 estiver indisponível, inicie com `uv run python manage.py runserver 127.0.0.1:8001 --noreload` e acesse [http://127.0.0.1:8001/entrar/](http://127.0.0.1:8001/entrar/).

Ao atualizar uma instalação, encerre o servidor e o coletor antigos. Copie o `db.sqlite3` para a pasta nova e rode `uv sync` e `uv run python manage.py migrate`. Se a versão anterior tinha faturas no SQLite, rode `uv run python manage.py importar_faturas_legadas` **antes do primeiro cadastro** para copiá-las a um JSON vazio. Se a versão anterior já usava JSON, copie também o `faturas.json` existente.

Acesse [http://localhost:8000](http://localhost:8000). Para entrar, use a senha definida com um dos usuários `tesoureiro`, `gestor`, `operador` ou `tecnico`. O comando de demonstração mantém as senhas de contas já existentes.

Em **Faturas → Cadastrar fatura**, o formulário abre com dados fictícios e um mês livre. Você pode editar tudo antes de salvar e usar o mesmo fluxo para mostrar a consulta, a edição ou a validação de campos.

Para ver medições e eventos, inicie a fonte e o coletor em dois terminais adicionais, na raiz do projeto.

```bash
# Terminal 2
uv run python tools/simular_inversores.py --demo
# Terminal 3
uv run python manage.py coletar_inversores
```

O coletor busca a primeira amostra ao encontrar um inversor ativo e usa o relógio do servidor nas execuções seguintes. A fonte didática disponibiliza Solar Alfa com INV-01 e INV-02 ativos e Solar Beta com INV-03 inativo. Consulte o [contrato da fonte e as decisões didáticas](docs/decisoes_didaticas.md).

## Testes funcionais · Selenium

Instale Firefox ou Chrome. O Selenium Manager normalmente resolve o driver na primeira execução. Se já estiver instalado, deixe o executável do driver no `PATH`. Para Chrome fora do local padrão, use `SELENIUM_CHROME_BINARY`.

Este comando inicia um SQLite e um JSON descartáveis, cria os quatro perfis, sobe o Django e executa um coletor real contra uma fonte isolada. Use-o para repetir a suíte sem interferir na demonstração anterior.

```bash
uv run python tools/testar_local.py --browser chrome
uv run python tools/testar_local.py --browser firefox --headed -- -k test_fp
uv run python tools/testar_local.py --pattern 'test_UCS00[6-9]_*.py' --timeout 12
```

O script Bash abaixo roda contra um ambiente de testes já preparado. Os testes de coleta usam a fonte local em `BVAPP_SIMULATOR_URL`, com o coletor iniciado com `--relogio-da-fonte`. Os testes de faturas usam os perfis de demonstração e a senha configurada em `BVAPP_DEMO_PASSWORD`. Use uma base dedicada.

```bash
./specs/tests/run_tests.sh --help
./specs/tests/run_tests.sh --browser chrome --url http://localhost:8000 --headless
./specs/tests/run_tests.sh -- -k test_rn1
./specs/tests/run_tests.sh -- specs/tests/test_UCS009_restricao_do_cadastro_de_fatura_ao_perfil_tesoureiro.py
```

| Variável | Padrão | Uso |
|---|---|---|
| `APP_BASE_URL` | `http://localhost:8000` | URL base |
| `SELENIUM_BROWSER` | Autodetectado pelo script, Firefox no Python | Navegador |
| `SELENIUM_HEADLESS` | `true` | Execução sem janela |
| `SELENIUM_TIMEOUT` | `10` | Espera padrão em segundos |
| `BVAPP_FAKER_SEED` | Aleatória | Semente opcional em base nova |
| `BVAPP_INVOICE_FILE` | `faturas.json` na raiz | Caminho do armazenamento de faturas |
| `BVAPP_SIMULATOR_URL` | `http://127.0.0.1:8765` | Fonte HTTP dos inversores |

## Testes unitários · unittest

```bash
uv run python -m unittest discover -s unit_tests -v
```

## Documentação e Git

- `specs/tests/` contém um arquivo por caso de uso, o runner Bash e as ações Selenium reutilizadas.
- `functional_tests/` guarda os cenários descritivos do ZIP original com a numeração UC001–UC012.
- [Requisitos 1.0](docs/requisitos-v1.md).
- [Rastreabilidade dos 18 CAs](docs/rastreabilidade.md) e [dúvidas para os stakeholders](docs/duvidas_stakeholders.md).
- [Evidências RED, GREEN e REFACTOR](docs/evidencias/README.md). Use `git log --reverse --oneline` na pasta do projeto para consultar os commits.
- Referências de implementação do professor. [Aula 06B](https://github.com/maxwellamaral/aula-eng-testes/tree/368bfe6ca28d0e84cac585e63152d5f3f1c9f057/docs/06b-automacao-testes-funcionais), [UC001 — Manter produtos](https://github.com/maxwellamaral/maxwellamaral.github.io/blob/2d2eccd66cf3e9c255c9c422182eaad39f079126/specs/tests/products/test_UCS001_manter_produtos.py) e [run_tests.sh do SCGP](https://github.com/maxwellamaral/maxwellamaral.github.io/blob/2d2eccd66cf3e9c255c9c422182eaad39f079126/specs/tests/run_tests.sh).

## Apresentação e entrega

Inicie o Django, entre como Tesoureiro e abra **Faturas → Cadastrar fatura**. Salve o exemplo, consulte o histórico e edite o valor da fatura. Entre como Gestor e exclua o registro com um motivo. Abra o `faturas.json` local para conferir a alteração e a marca da exclusão. As evidências dos testes funcional e unitário e o histórico de commits estão na [pasta de evidências](docs/evidencias/README.md).

Para entregar, publique a pasta do projeto em um repositório Git acessível ao professor e envie o link. O diretório já contém o histórico de commits. Preserve esse histórico ao configurar o remoto e enviar a branch `main`. Os arquivos de dados locais estão ignorados pelo Git.
