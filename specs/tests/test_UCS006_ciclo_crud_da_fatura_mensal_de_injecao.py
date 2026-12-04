"""
UC006 - Ciclo CRUD da fatura mensal de injeção

Objetivo: Documentar o fluxo completo de cadastro, consulta, atualização e exclusão lógica de uma fatura mensal.

Requisitos:
- Feature 23849 - Cadastro manual de Injeção de Energia mensal; CAs 25769 e 25773. Para fechar CRUD, atualização da Feature 28855 e exclusão da Feature 23853 são incluídas somente neste cenário.

Ator:
- Tesoureiro; Gestor para a etapa de exclusão, conforme feature externa usada para fechar CRUD.

Pré-condições:
- Cadastro, consulta histórica, edição e exclusão lógica estão disponíveis para a execução documental.
- A edição (Feature 28855) e a exclusão (Feature 23853) são pré-condições/etapas de fechamento do CRUD; não ampliam a rastreabilidade dos CAs próprios da Feature 23849.

Dados de teste:
- Usina Solar Alfa; 03/2026; Energia Injetada=1200; Energia Consumida=400; Créditos de Energia=200; Valores Financeiros=500; energias em kWh, valor em R$ e PDF opcional.

Resultado esperado (resumo):
- A fatura é salva e aparece em até cinco segundos na consulta histórica; a atualização reflete na consulta posterior e a exclusão lógica a retira da listagem padrão conforme as features externas.

Autor: Omar Henrique
"""

import json
import os
import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from faker import Faker
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select, WebDriverWait

from specs.tests.support import InvoiceActions, create_driver

BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:8000").rstrip("/")
BROWSER = os.getenv("SELENIUM_BROWSER", "firefox").lower()
HEADLESS = os.getenv("SELENIUM_HEADLESS", "true").lower() in ("1", "true", "yes")
WAIT_TIMEOUT = int(os.getenv("SELENIUM_TIMEOUT", "10"))

ROUTES = {
    "login": f"{BASE_URL}/entrar/",
    "historico": f"{BASE_URL}/faturas/",
    "cadastrar": f"{BASE_URL}/faturas/nova/",
}

LOCATORS = {
    "pdf_input": (By.ID, "id_pdf_file"),
    "pdf_download": (By.LINK_TEXT, "Baixar PDF"),
    "username": (By.ID, "id_username"),
    "password": (By.ID, "id_password"),
    "login": (By.ID, "entrar"),
    "user": (By.ID, "usuario-atual"),
    "plant": (By.ID, "id_plant"),
    "period": (By.ID, "id_period"),
    "injected": (By.ID, "id_injected"),
    "consumed": (By.ID, "id_consumed"),
    "credits": (By.ID, "id_credits"),
    "amount": (By.ID, "id_amount"),
    "save": (By.ID, "salvar"),
    "success": (By.CSS_SELECTOR, "[role='status']"),
    "error": (By.CSS_SELECTOR, ".errorlist"),
    "denied": (By.ID, "acesso-negado"),
    "table": (By.ID, "faturas"),
    "filter_period": (By.ID, "id_filter_period"),
    "filter": (By.ID, "filtrar"),
    "rows": (By.CSS_SELECTOR, "#faturas tbody tr[data-period]"),
    "cells": (By.TAG_NAME, "td"),
    "edit": (By.CSS_SELECTOR, "[data-action='editar']"),
    "delete": (By.CSS_SELECTOR, "[data-action='excluir']"),
    "confirm": (By.ID, "confirmar"),
    "deletion_reason": (By.ID, "id_reason"),
}


def build_driver():
    """Inicializa Firefox ou Chrome conforme as variáveis de ambiente."""
    return create_driver(BROWSER, HEADLESS)


class UC006FunctionalTest(InvoiceActions, unittest.TestCase):
    """Cenários funcionais de UC006 pelo navegador."""

    routes = ROUTES
    locators = LOCATORS

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = Faker("pt_BR")
        if seed := os.getenv("BVAPP_FAKER_SEED"):
            cls.fake.seed_instance(int(seed) + 6)

    def setUp(self) -> None:
        self.driver = build_driver()
        self.wait = WebDriverWait(self.driver, WAIT_TIMEOUT)

    def tearDown(self) -> None:
        self.driver.quit()

    def _verificar_arquivo_fatura(self, data, *, excluida=False):
        path = os.getenv("BVAPP_INVOICE_FILE")
        if not path:
            return
        file = Path(path)
        self.assertTrue(file.is_file(), "A interface deve persistir o CRUD em faturas.json.")
        with file.open(encoding="utf-8") as stream:
            records = json.load(stream)
        matching = [item for item in records if item["plant"] == data["plant"]
                    and item["period"] == f'{data["period"]}-01']
        self.assertEqual(len(matching), 1)
        record = matching[0]
        for field in ("injected", "consumed", "credits", "amount"):
            self.assertEqual(Decimal(record[field]), Decimal(data[field]))
        self.assertEqual(bool(record["deleted_at"]), excluida)

    def test_fp_cadastrar_consultar_editar_excluir_fatura(self):
        """Executa cadastro, consulta, atualização e exclusão lógica com os perfis prescritos."""
        data = self._gerar_fatura()
        self._login("tesoureiro")
        self._cadastrar(data)
        self._message("success", "Fatura cadastrada")
        row = self._verificar_fatura(data)
        self._verificar_arquivo_fatura(data)

        row.find_element(*LOCATORS["edit"]).click()
        data["injected"] = str(int(data["injected"]) + 50)
        self._fill_text("injected", data["injected"])
        self._click("save")
        self._message("success", "Fatura atualizada")
        self._verificar_fatura(data)
        self._verificar_arquivo_fatura(data)

        self._login("gestor")
        row = self._verificar_fatura(data)
        row.find_element(*LOCATORS["delete"]).click()
        self._fill_text("deletion_reason", self.fake.sentence())
        self._click("confirm")
        self._message("success", "Fatura excluída")
        self.assertEqual(self._linhas_periodo(data["period"]), [])
        self._verificar_arquivo_fatura(data, excluida=True)

    def test_rn1_salvar_fatura(self):
        """Salva todos os dados da fatura informados pelo Tesoureiro."""
        data = self._gerar_fatura()
        self._login("tesoureiro")
        self._cadastrar(data)
        self._message("success", "Fatura cadastrada")
        self._verificar_fatura(data)

    def test_rn2_listar_fatura_apos_salvar(self):
        """Confere que a resposta de salvamento já conduz ao histórico com a nova fatura."""
        data = self._gerar_fatura()
        self._login("tesoureiro")
        self._cadastrar(data)
        self._message("success", "Fatura cadastrada")
        self.assertEqual(self.driver.current_url, ROUTES["historico"])
        self._find("table")
        self.assertTrue(any(row.get_dom_attribute("data-period") == data["period"]
                            for row in self.driver.find_elements(*LOCATORS["rows"])))

    def test_a1_preencher_exemplo_de_fatura(self):
        """Abre o cadastro com um exemplo editável e um período livre, sem salvar a ficha."""
        self._login("tesoureiro")
        self._visit("cadastrar")
        first_period = self._find("period").get_property("value")
        self.assertRegex(first_period, r"^[0-9]{4}-[0-9]{2}$")
        self.assertIn("Solar Alfa", Select(self._find("plant")).first_selected_option.text)
        self.assertEqual(Decimal(self._find("injected").get_property("value")), Decimal("950"))
        self.assertEqual(self._linhas_periodo(first_period), [])
        self._visit("cadastrar")
        self._click("save")
        self._message("success", "Fatura cadastrada")
        self._visit("cadastrar")
        self.assertNotEqual(self._find("period").get_property("value"), first_period)

    def test_a1_campos_e_unidades(self):
        """Salva zero e centavos nos campos obrigatórios sem exigir anexo."""
        self._login("tesoureiro")
        data = self._gerar_fatura()
        data.update(injected="0", consumed="0.09", credits="1.01", amount="0.24")
        self._cadastrar(data)
        self._message("success", "Fatura cadastrada")
        self._verificar_fatura(data)

    def test_a2_prazo_historico(self):
        """Mostra a fatura no histórico em até cinco segundos após salvar."""
        self._login("tesoureiro")
        data = self._gerar_fatura()
        self._visit("cadastrar")
        self._preencher_fatura(data)
        started = monotonic()
        self._click("save")
        self._wait_for_dom(
            lambda driver: driver.current_url == ROUTES["historico"] and any(
                row.get_dom_attribute("data-period") == data["period"]
                for row in driver.find_elements(*LOCATORS["rows"])
            ),
            timeout=max(0, 5 - (monotonic() - started)),
        )
        self.assertLessEqual(monotonic() - started, 5)

    def test_a3_anexo_pdf(self):
        """Rejeita texto disfarçado de PDF e salva um PDF válido no histórico."""
        self._login("tesoureiro")
        data = self._gerar_fatura()
        pdf = Path(__file__).with_name("fixtures") / "fatura.pdf"
        with TemporaryDirectory() as directory:
            forged = Path(directory) / "fatura.pdf"
            forged.write_text("texto com extensao pdf")
            self._visit("cadastrar")
            self._preencher_fatura(data)
            self._find("pdf_input").send_keys(str(forged))
            self._click("save")
            self._message("error", "PDF válido")
            self.assertEqual(self._linhas_periodo(data["period"]), [])

        self._visit("cadastrar")
        self._preencher_fatura(data)
        self._find("pdf_input").send_keys(str(pdf))
        self._click("save")
        self._message("success", "Fatura cadastrada")
        row = self._verificar_fatura(data)
        self.assertTrue(row.find_element(*LOCATORS["pdf_download"]).is_displayed())


if __name__ == "__main__":
    unittest.main()
