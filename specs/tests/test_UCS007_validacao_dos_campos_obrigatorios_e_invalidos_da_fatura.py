"""
UC007 - Validação dos campos obrigatórios e inválidos da fatura

Objetivo: Verificar a validação dos campos da fatura antes do salvamento.

Requisitos:
- Feature 23849 - Cadastro manual de Injeção de Energia mensal; CA 25770.

Ator:
- Tesoureiro

Pré-condições:
- Os campos da fatura são obrigatórios, com exceção do PDF.

Dados de teste:
- Usina Solar Alfa; 03/2026; campos numéricos de referência: 1200, 400, 200 e 500; valores não negativos com até duas casas decimais.

Resultado esperado (resumo):
- Todos os campos obrigatórios são validados antes do salvamento; campos inválidos geram erro.

Autor: Omar Henrique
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


class UC007FunctionalTest(InvoiceActions, unittest.TestCase):
    """Cenários funcionais de UC007 pelo navegador."""

    routes = ROUTES
    locators = LOCATORS

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = Faker("pt_BR")
        if seed := os.getenv("BVAPP_FAKER_SEED"):
            cls.fake.seed_instance(int(seed) + 7)

    def setUp(self) -> None:
        self.driver = build_driver()
        self.wait = WebDriverWait(self.driver, WAIT_TIMEOUT)

    def tearDown(self) -> None:
        self.driver.quit()

    def _verificar_rejeicao(self, data, field, value, message):
        self._cadastrar({**data, field: value})
        self._message("error", message)
        self.assertEqual(self._linhas_periodo(data["period"]), [])

    def test_fp_rejeitar_campo_obrigatorio_ausente(self):
        """Envia a fatura sem energia injetada e verifica mensagem e ausência no histórico."""
        self._login("tesoureiro")
        self._verificar_rejeicao(self._gerar_fatura(), "injected", "", "Campo obrigatório")

    def test_a1_rejeitar_valor_invalido(self):
        """Rejeita valor negativo ou com mais de duas casas decimais."""
        self._login("tesoureiro")
        for value, message in (("-1", "zero ou maior"), ("1.234", "2 casas decimais")):
            with self.subTest(value=value):
                self._verificar_rejeicao(self._gerar_fatura(), "amount", value, message)

    def test_a2_aceitar_formulario_completo(self):
        """Aceita os campos preenchidos com dados válidos no recorte didático."""
        self._login("tesoureiro")
        data = self._gerar_fatura()
        self._cadastrar(data)
        self._message("success", "Fatura cadastrada")
        self._verificar_fatura(data)

    def test_rn1_validar_campos_antes_de_salvar(self):
        """Verifica obrigatoriedade e valor inválido antes de qualquer persistência."""
        self._login("tesoureiro")
        data = self._gerar_fatura()
        for field, value, message in (("credits", "", "Campo obrigatório"), ("consumed", "-1", "zero ou maior")):
            with self.subTest(field=field):
                self._verificar_rejeicao(data, field, value, message)


if __name__ == "__main__":
    unittest.main()
