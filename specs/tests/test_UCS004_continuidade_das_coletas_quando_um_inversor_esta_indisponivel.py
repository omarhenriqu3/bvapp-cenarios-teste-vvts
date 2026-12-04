"""
UC004 - Continuidade das coletas quando um inversor está indisponível

Objetivo: Verificar que a indisponibilidade de um inversor não interrompe a coleta dos demais.

Requisitos:
- Feature 23817 - Coleta automática de dados; CA 24966.

Ator:
- Sistema BVapp (processo automático)

Pré-condições:
- INV-01 e INV-02 pertencem à Usina Solar Alfa; INV-02 responde à coleta. A definição objetiva de indisponibilidade deve ser esclarecida (D05).

Dados de teste:
- INV-01 indisponível conforme condição definida pelos stakeholders; INV-02 disponível; ciclo 03/2026 (D05).

Resultado esperado (resumo):
- O sistema mantém a coleta dos demais inversores mesmo quando um deles está indisponível.

Autor: Omar Henrique

Dúvidas para os stakeholders:
- D05
"""

import os
import unittest

from faker import Faker
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from specs.tests.support import TelemetryActions, create_driver

BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:8000").rstrip("/")
BROWSER = os.getenv("SELENIUM_BROWSER", "firefox").lower()
HEADLESS = os.getenv("SELENIUM_HEADLESS", "true").lower() in ("1", "true", "yes")
WAIT_TIMEOUT = int(os.getenv("SELENIUM_TIMEOUT", "10"))

ROUTES = {
    "medicoes": f"{BASE_URL}/medicoes/",
    "eventos": f"{BASE_URL}/eventos/",
}

LOCATORS = {
    "table": (By.ID, "registros"),
    "filter_inverter": (By.ID, "id_inverter"),
    "filter": (By.ID, "filtrar"),
    "readings": (By.CSS_SELECTOR, "#registros tbody tr"),
    "events": (By.CSS_SELECTOR, "#registros tbody tr"),
    "attempts": (By.CSS_SELECTOR, "#tentativas tbody tr"),
    "cells": (By.TAG_NAME, "td"),
}


def build_driver():
    """Inicializa Firefox ou Chrome conforme as variáveis de ambiente."""
    return create_driver(BROWSER, HEADLESS)


class UC004FunctionalTest(TelemetryActions, unittest.TestCase):
    """Cenários funcionais de UC004 pelo navegador."""

    routes = ROUTES
    locators = LOCATORS

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = Faker("pt_BR")
        if seed := os.getenv("BVAPP_FAKER_SEED"):
            cls.fake.seed_instance(int(seed) + 4)

    def setUp(self) -> None:
        self.driver = build_driver()
        self.wait = WebDriverWait(self.driver, WAIT_TIMEOUT)

    def tearDown(self) -> None:
        self.driver.quit()

    def _verificar_continuidade(self):
        indisponivel = self._gerar_inversor(mode="offline")
        disponivel = self._gerar_inversor("INV-02")
        self._publicar_fonte(indisponivel, disponivel)
        self._registros("medicoes", indisponivel)
        attempt, = self._aguardar_registros("attempts", 1)
        self.assertEqual(attempt[0:3], [indisponivel["code"], "leitura", "falha"])
        self._registros("medicoes", disponivel)
        reading, = self._aguardar_registros("readings", 1)
        self.assertEqual(reading[:5], [disponivel["code"], disponivel["plant"],
            self._hora_da_medicao(disponivel), disponivel["power"], disponivel["energy"],
        ])

    def test_fp_continuar_coleta(self):
        """Consulta o sucesso de INV-02 no mesmo ciclo em que INV-01 está indisponível."""
        self._verificar_continuidade()

    def test_rn1_isolar_coletas(self):
        """Confere que a falha registrada para um inversor não afeta o outro."""
        self._verificar_continuidade()

    def test_a1_indisponibilidade_indefinida(self):
        """Considera a indisponibilidade uma falha de resposta da fonte."""
        inverter = self._gerar_inversor(mode="offline")
        self._publicar_fonte(inverter)
        self._registros("medicoes", inverter)
        attempt, = self._aguardar_registros("attempts", 1)
        self.assertEqual(attempt[:3], [inverter["code"], "leitura", "falha"])
        self.assertIn("offline", attempt[5])
        self.assertEqual(self.driver.find_elements(*LOCATORS["readings"]), [])

    def test_a2_varios_indisponiveis(self):
        """Duas falhas de comunicação não impedem a leitura de um terceiro inversor."""
        first = self._gerar_inversor(mode="offline")
        second = self._gerar_inversor("INV-02", mode="timeout")
        healthy = self._gerar_inversor("INV-03", "Solar Beta")
        self._publicar_fonte(first, second, healthy)
        for inverter in (first, second):
            self._registros("medicoes", inverter)
            attempt, = self._aguardar_registros("attempts", 1)
            self.assertEqual(attempt[2], "falha")
        self._registros("medicoes", healthy)
        reading, = self._aguardar_registros("readings", 1)
        self.assertEqual(reading[:2], [healthy["code"], healthy["plant"]])


if __name__ == "__main__":
    unittest.main()
