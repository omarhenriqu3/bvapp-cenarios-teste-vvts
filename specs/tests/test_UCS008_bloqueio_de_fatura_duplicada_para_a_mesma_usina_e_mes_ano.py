"""
UC008 - Bloqueio de fatura duplicada para a mesma usina e mês/ano

Objetivo: Verificar que o sistema impede cadastrar fatura duplicada para a mesma combinação de mês/ano e usina.

Requisitos:
- Feature 23849 - Cadastro manual de Injeção de Energia mensal; CA 25771.

Ator:
- Tesoureiro

Pré-condições:
- Já existe uma fatura cadastrada para Usina Solar Alfa em 03/2026.

Dados de teste:
- Usina Solar Alfa; 03/2026; fatura existente com valores de referência 1200, 400, 200 e 500.

Resultado esperado (resumo):
- O sistema impede o cadastro de outra fatura para o mesmo mês/ano e usina.

Autor: Omar Henrique

Dúvidas para os stakeholders:
- D08
"""

import os
import unittest

from faker import Faker
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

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
    "edit": (By.CSS_SELECTOR, "[data-action='editar']"),
    "delete": (By.CSS_SELECTOR, "[data-action='excluir']"),
    "confirm": (By.ID, "confirmar"),
    "deletion_reason": (By.ID, "id_reason"),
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
}


def build_driver():
    """Inicializa Firefox ou Chrome conforme as variáveis de ambiente."""
    return create_driver(BROWSER, HEADLESS)


class UC008FunctionalTest(InvoiceActions, unittest.TestCase):
    """Cenários funcionais de UC008 pelo navegador."""

    routes = ROUTES
    locators = LOCATORS

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = Faker("pt_BR")
        if seed := os.getenv("BVAPP_FAKER_SEED"):
            cls.fake.seed_instance(int(seed) + 8)

    def setUp(self) -> None:
        self.driver = build_driver()
        self.wait = WebDriverWait(self.driver, WAIT_TIMEOUT)

    def tearDown(self) -> None:
        self.driver.quit()

    def _verificar_duplicidade(self):
        data = self._gerar_fatura()
        self._login("tesoureiro")
        self._cadastrar(data)
        self._message("success", "Fatura cadastrada")

        self._cadastrar({**data, "injected": str(int(data["injected"]) + 1)})
        self._message("error", "Já existe uma fatura")
        self._verificar_fatura(data)

    def test_fp_bloquear_cadastro_duplicado(self):
        """Prepara a fatura existente e confirma que duplicá-la mantém um único registro."""
        self._verificar_duplicidade()

    def test_a1_repetir_usina_e_periodo(self):
        """Repete usina e mês/ano com outro valor e verifica a rejeição."""
        self._verificar_duplicidade()

    def test_rn1_garantir_unicidade_por_usina_e_periodo(self):
        """Confere que mudar os valores não contorna a unicidade por usina e período."""
        self._verificar_duplicidade()

    def test_a2_fatura_excluida_logicamente(self):
        """A exclusão retira a fatura do histórico e conserva a chave de unicidade."""
        data = self._gerar_fatura()
        self._login("tesoureiro")
        self._cadastrar(data)
        self._message("success", "Fatura cadastrada")
        self._login("gestor")
        row = self._verificar_fatura(data)
        row.find_element(*LOCATORS["delete"]).click()
        self._fill_text("deletion_reason", "Exclusão de exemplo")
        self._click("confirm")
        self._message("success", "Fatura excluída")
        self.assertEqual(self._linhas_periodo(data["period"]), [])
        self._login("tesoureiro")
        self._cadastrar(data)
        self._message("error", "Já existe uma fatura")

    def test_a3_fatura_substituida(self):
        """Uma correção altera o registro existente e conserva um único item no histórico."""
        data = self._gerar_fatura()
        self._login("tesoureiro")
        self._cadastrar(data)
        self._message("success", "Fatura cadastrada")
        row = self._verificar_fatura(data)
        row.find_element(*LOCATORS["edit"]).click()
        data["amount"] = str(int(data["amount"]) + 10)
        self._fill_text("amount", data["amount"])
        self._click("save")
        self._message("success", "Fatura atualizada")
        self._verificar_fatura(data)


if __name__ == "__main__":
    unittest.main()
