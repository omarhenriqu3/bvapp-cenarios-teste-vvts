"""
UC005 - Disponibilização dos dados para consulta em até 1 minuto

Objetivo: Verificar o prazo de disponibilidade dos dados após o ciclo de coleta ser concluído.

Requisitos:
- Feature 23817 - Coleta automática de dados; CA 24967.

Ator:
- Operador de Usina

Pré-condições:
- Há um ciclo concluído para INV-01 e um recurso de consulta disponível para verificar a leitura; o detalhe do mecanismo de consulta pertence à integração com a feature correspondente.

Dados de teste:
- Usina Solar Alfa; INV-01; ciclo de referência 03/2026; limite de disponibilidade 1 minuto.

Resultado esperado (resumo):
- Os dados coletados ficam disponíveis para consulta em até 1 minuto após o ciclo ser concluído.

Autor: Omar Henrique

Dúvidas para os stakeholders:
- Nenhuma dúvida específica identificada para este cenário.
"""

import os
import unittest
from datetime import datetime, timezone

from faker import Faker
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from specs.tests.support import TelemetryActions, create_driver

BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:8000").rstrip("/")
BROWSER = os.getenv("SELENIUM_BROWSER", "firefox").lower()
HEADLESS = os.getenv("SELENIUM_HEADLESS", "true").lower() in ("1", "true", "yes")
WAIT_TIMEOUT = int(os.getenv("SELENIUM_TIMEOUT", "10"))

ROUTES = {
    "login": f"{BASE_URL}/entrar/",
    "medicoes": f"{BASE_URL}/medicoes/",
    "eventos": f"{BASE_URL}/eventos/",
}

LOCATORS = {
    "empty": (By.ID, "sem-registros"),
    "username": (By.ID, "id_username"),
    "password": (By.ID, "id_password"),
    "login": (By.ID, "entrar"),
    "user": (By.ID, "usuario-atual"),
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


class UC005FunctionalTest(TelemetryActions, unittest.TestCase):
    """Cenários funcionais de UC005 pelo navegador."""

    routes = ROUTES
    locators = LOCATORS

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = Faker("pt_BR")
        if seed := os.getenv("BVAPP_FAKER_SEED"):
            cls.fake.seed_instance(int(seed) + 5)

    def setUp(self) -> None:
        self.driver = build_driver()
        self.wait = WebDriverWait(self.driver, WAIT_TIMEOUT)

    def tearDown(self) -> None:
        self.driver.quit()

    def _verificar_prazo(self):
        inverter = self._gerar_inversor()
        self._login("operador")
        self._publicar_fonte(inverter)
        self._registros("medicoes", inverter)
        row, = self._aguardar_registros("readings", 1, timeout=60)
        self.assertEqual(row[:5], [inverter["code"], inverter["plant"],
            self._hora_da_medicao(inverter), inverter["power"], inverter["energy"],
        ])
        completed_at = datetime.fromisoformat(row[5])
        elapsed = (datetime.now(timezone.utc) - completed_at).total_seconds()
        self.assertGreaterEqual(elapsed, 0)
        self.assertLessEqual(elapsed, 60, "A leitura ultrapassou o prazo de disponibilização.")

    def test_fp_consultar_apos_conclusao(self):
        """Consulta a leitura após a conclusão do ciclo e valida a associação."""
        self._verificar_prazo()

    def test_a1_falhar_se_fora_do_prazo(self):
        """O teste falha se a consulta não encontrar a leitura dentro do prazo de 60 segundos."""
        self._verificar_prazo()

    def test_rn1_disponibilizar_em_um_minuto(self):
        """Calcula o tempo entre a conclusão registrada e a disponibilidade observada."""
        self._verificar_prazo()

    def test_a2_consultar_antes_da_conclusao(self):
        """Antes da primeira coleta bem-sucedida, a consulta fica vazia."""
        inverter = self._gerar_inversor(mode="timeout")
        self._login("operador")
        self._publicar_fonte(inverter)
        self._registros("medicoes", inverter)
        self._aguardar_registros("attempts", 1)
        self.assertEqual(self.driver.find_elements(*LOCATORS["readings"]), [])
        self._message("empty", "Nenhum registro encontrado")
        self._avancar_relogio(inverter, seconds=int(os.getenv("BVAPP_RETRY_INTERVAL", "60")), mode="online")
        self._registros("medicoes", inverter)
        reading, = self._aguardar_registros("readings", 1)
        self.assertEqual(reading[0], inverter["code"])


if __name__ == "__main__":
    unittest.main()
