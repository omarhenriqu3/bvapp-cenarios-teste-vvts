"""
UC009 - Restrição do cadastro de fatura ao perfil Tesoureiro

Objetivo: Verificar que somente o perfil Tesoureiro tem acesso à funcionalidade de cadastro de fatura.

Requisitos:
- Feature 23849 - Cadastro manual de Injeção de Energia mensal; CAs 25772 e 25774 (duplicados; cobertos em conjunto).

Ator:
- Tesoureiro; Gestor; Operador de Usina; Técnico de Manutenção.

Pré-condições:
- Existem usuários associados aos quatro perfis definidos para os testes.

Dados de teste:
- Usina Solar Alfa; 03/2026; perfis Tesoureiro, Gestor, Operador de Usina e Técnico de Manutenção.

Resultado esperado (resumo):
- O perfil Tesoureiro tem acesso ao cadastro; os demais perfis não têm acesso.

Autor: Omar Henrique

Dúvidas para os stakeholders:
- Nenhuma dúvida específica identificada para este cenário.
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


class UC009FunctionalTest(InvoiceActions, unittest.TestCase):
    """Cenários funcionais de UC009 pelo navegador."""

    routes = ROUTES
    locators = LOCATORS

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = Faker("pt_BR")
        if seed := os.getenv("BVAPP_FAKER_SEED"):
            cls.fake.seed_instance(int(seed) + 9)

    def setUp(self) -> None:
        self.driver = build_driver()
        self.wait = WebDriverWait(self.driver, WAIT_TIMEOUT)

    def tearDown(self) -> None:
        self.driver.quit()

    def _verificar_perfil(self, username, allowed):
        self._login(username)
        self._visit("cadastrar")
        if allowed:
            self.assertTrue(self._find("save").is_displayed())
        else:
            self._message("denied", "Acesso restrito")

    def test_fp_permitir_tesoureiro(self):
        """Permite ao Tesoureiro autenticado abrir o formulário de cadastro."""
        self._verificar_perfil("tesoureiro", True)

    def test_a1_bloquear_gestor(self):
        """Bloqueia acesso direto do Gestor ao cadastro."""
        self._verificar_perfil("gestor", False)

    def test_a2_bloquear_operador_de_usina(self):
        """Bloqueia acesso direto do Operador ao cadastro."""
        self._verificar_perfil("operador", False)

    def test_a3_bloquear_tecnico_de_manutencao(self):
        """Bloqueia acesso direto do Técnico ao cadastro."""
        self._verificar_perfil("tecnico", False)

    def test_rn1_restringir_cadastro_ao_tesoureiro(self):
        """Compara os quatro perfis para a regra comum aos CAs 25772 e 25774."""
        for user, allowed in (("tesoureiro", True), ("gestor", False), ("operador", False), ("tecnico", False)):
            with self.subTest(user=user):
                self._verificar_perfil(user, allowed)


if __name__ == "__main__":
    unittest.main()
