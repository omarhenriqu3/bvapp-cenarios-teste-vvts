"""
UC002 - Registro de timestamp e associação da leitura ao inversor

Objetivo: Verificar o registro de data e hora e a persistência das leituras associadas ao inversor correspondente.

Requisitos:
- Feature 23817 - Coleta automática de dados; CAs 24963 e 28851.

Ator:
- Sistema BVapp (processo automático)

Pré-condições:
- Há um ciclo de coleta concluído para INV-01, da Usina Solar Alfa.

Dados de teste:
- INV-01; Usina Solar Alfa; data/hora de referência 2026-03-01 10:00; fuso UTC-03:00 e precisão de um segundo.

Resultado esperado (resumo):
- Cada coleta registra data e hora associadas ao inversor correspondente e toda leitura obtida é armazenada.

Autor: Omar Henrique

Dúvidas para os stakeholders:
- D02
- D06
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


class UC002FunctionalTest(TelemetryActions, unittest.TestCase):
    """Cenários funcionais de UC002 pelo navegador."""

    routes = ROUTES
    locators = LOCATORS

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = Faker("pt_BR")
        if seed := os.getenv("BVAPP_FAKER_SEED"):
            cls.fake.seed_instance(int(seed) + 2)

    def setUp(self) -> None:
        self.driver = build_driver()
        self.wait = WebDriverWait(self.driver, WAIT_TIMEOUT)

    def tearDown(self) -> None:
        self.driver.quit()

    def _consultar_leitura_persistida(self):
        inverter = self._gerar_inversor()
        self._publicar_fonte(inverter)
        self._registros("medicoes", inverter)
        row, = self._aguardar_registros("readings", 1)
        self.assertEqual(row[:5], [inverter["code"], inverter["plant"],
            self._hora_da_medicao(inverter), inverter["power"], inverter["energy"],
        ])
        self.driver.refresh()
        self.assertEqual(self._aguardar_registros("readings", 1), [row])

    def test_fp_registrar_leitura(self):
        """Confere data, hora e associação à usina e ao inversor na consulta."""
        self._consultar_leitura_persistida()

    def test_rn1_associar_timestamp(self):
        """Confere o timestamp de referência no mesmo registro que identifica o inversor."""
        self._consultar_leitura_persistida()

    def test_rn2_armazenar_leitura(self):
        """Confere que o valor coletado continua disponível em nova requisição."""
        self._consultar_leitura_persistida()

    def test_a1_associacao_indefinida(self):
        """Rejeita uma leitura que a fonte identifica como sendo de outro inversor."""
        inverter = self._gerar_inversor(reading_code="INV-DIFERENTE")
        self._publicar_fonte(inverter)
        self._registros("medicoes", inverter)
        attempt, = self._aguardar_registros("attempts", 1)
        self.assertEqual(attempt[:3], [inverter["code"], "leitura", "falha"])
        self.assertIn("outro inversor", attempt[5])
        self.assertEqual(self.driver.find_elements(*LOCATORS["readings"]), [])

    def test_a2_precisao_timestamp(self):
        """Exibe a hora de coleta em UTC-03:00 com precisão de um segundo."""
        inverter = self._gerar_inversor(now="2026-03-01T13:00:00.987654+00:00")
        self._publicar_fonte(inverter)
        self._registros("medicoes", inverter)
        reading, = self._aguardar_registros("readings", 1)
        self.assertEqual(reading[2], "2026-03-01T10:00:00-03:00")

    def test_a3_analise(self):
        """Consulta leituras pela identificação do inversor, separadas por usina."""
        alfa = self._gerar_inversor()
        beta = self._gerar_inversor("INV-03", "Solar Beta")
        self._publicar_fonte(alfa, beta)
        for inverter in (alfa, beta):
            self._registros("medicoes", inverter)
            reading, = self._aguardar_registros("readings", 1)
            self.assertEqual(reading[:2], [inverter["code"], inverter["plant"]])


if __name__ == "__main__":
    unittest.main()
