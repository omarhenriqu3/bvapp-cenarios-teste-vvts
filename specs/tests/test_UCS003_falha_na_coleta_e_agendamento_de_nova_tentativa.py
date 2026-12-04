"""
UC003 - Falha na coleta e agendamento de nova tentativa

Objetivo: Verificar o registro de uma tentativa de coleta falha e o agendamento de nova tentativa.

Requisitos:
- Feature 23817 - Coleta automática de dados; CA 24965.

Ator:
- Sistema BVapp (processo automático)

Pré-condições:
- O timeout de 30 segundos está definido. A quantidade e o intervalo das retentativas aguardam confirmação da RF-4.1.03 (D03).

Dados de teste:
- INV-01; Usina Solar Alfa; ciclo 03/2026; tempo limite de 30 segundos e retentativas configuráveis.

Resultado esperado (resumo):
- Quando uma coleta não é concluída no tempo esperado, o sistema registra a tentativa como falha e agenda nova tentativa. Após esgotá-las, mostra o inversor offline e registra a falha.

Autor: Omar Henrique

Dúvidas para os stakeholders:
- D03
"""

import os
import unittest
from datetime import datetime, timedelta

from faker import Faker
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from specs.tests.support import TelemetryActions, create_driver

BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:8000").rstrip("/")
BROWSER = os.getenv("SELENIUM_BROWSER", "firefox").lower()
HEADLESS = os.getenv("SELENIUM_HEADLESS", "true").lower() in ("1", "true", "yes")
WAIT_TIMEOUT = int(os.getenv("SELENIUM_TIMEOUT", "10"))

ROUTES = {
    "dashboard": f"{BASE_URL}/dashboard/",
    "medicoes": f"{BASE_URL}/medicoes/",
    "eventos": f"{BASE_URL}/eventos/",
}

LOCATORS = {
    "failure_reason": (By.CSS_SELECTOR, "[data-failure-reason]"),
    "dashboard_status": (By.CSS_SELECTOR, "[data-status='offline']"),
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


class UC003FunctionalTest(TelemetryActions, unittest.TestCase):
    """Cenários funcionais de UC003 pelo navegador."""

    routes = ROUTES
    locators = LOCATORS

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = Faker("pt_BR")
        if seed := os.getenv("BVAPP_FAKER_SEED"):
            cls.fake.seed_instance(int(seed) + 3)

    def setUp(self) -> None:
        self.driver = build_driver()
        self.wait = WebDriverWait(self.driver, WAIT_TIMEOUT)

    def tearDown(self) -> None:
        self.driver.quit()

    def _verificar_falha_e_retentativa(self):
        inverter = self._gerar_inversor(mode="timeout")
        self._publicar_fonte(inverter)
        self._registros("medicoes", inverter)
        attempt, = self._aguardar_registros("attempts", 1)
        self.assertEqual(attempt[:4], [inverter["code"], "leitura", "falha", inverter["now"]])
        retry_at = datetime.fromisoformat(attempt[4])
        delay = int(os.getenv("BVAPP_RETRY_INTERVAL", "60"))
        self.assertEqual(retry_at, datetime.fromisoformat(inverter["now"]) + timedelta(seconds=delay))
        self._avancar_relogio(inverter, seconds=delay, mode="online")
        self._registros("medicoes", inverter)
        reading, = self._aguardar_registros("readings", 1)
        self.assertEqual(reading[2:5], [self._hora_da_medicao(inverter), inverter["power"], inverter["energy"]])
        self.assertEqual(self._aguardar_registros("attempts", 2)[1][2], "ok")

    def test_fp_registrar_falha_e_reagendar(self):
        """Verifica que o timeout da fonte é registrado e uma nova tentativa coleta o valor."""
        self._verificar_falha_e_retentativa()

    def test_rn1_politica_de_retentativa(self):
        """Compara o reagendamento com o intervalo parametrizado do ambiente didático."""
        self._verificar_falha_e_retentativa()

    def test_a1_rf_nao_disponivel(self):
        """Confere a política configurável adotada para a demonstração."""
        inverter = self._gerar_inversor(mode="timeout")
        self._publicar_fonte(inverter)
        delay = int(os.getenv("BVAPP_RETRY_INTERVAL", "60"))
        retries = int(os.getenv("BVAPP_RETRIES", "2"))
        initial = datetime.fromisoformat(inverter["now"])
        for index in range(retries + 1):
            self._registros("medicoes", inverter)
            rows = self._aguardar_registros("attempts", index + 1)
            self.assertEqual(rows[index][2], "falha")
            self.assertEqual(datetime.fromisoformat(rows[index][3]), initial + timedelta(seconds=index * delay))
            if index < retries:
                self._avancar_relogio(inverter, seconds=delay)
        self.assertEqual(len(rows), retries + 1)

    def test_a2_tentativas_esgotadas(self):
        """Mostra o inversor offline e a falha de coleta nas duas consultas."""
        inverter = self._gerar_inversor(mode="timeout")
        self._publicar_fonte(inverter)
        delay = int(os.getenv("BVAPP_RETRY_INTERVAL", "60"))
        retries = int(os.getenv("BVAPP_RETRIES", "2"))
        for attempt in range(retries + 1):
            self._registros("medicoes", inverter)
            self._aguardar_registros("attempts", attempt + 1)
            if attempt < retries:
                self._avancar_relogio(inverter, seconds=delay)
        self._registros("dashboard", inverter)
        self._message("dashboard_status", "Offline")
        self._message("failure_reason", "timeout")
        self._registros("eventos", inverter)
        attempts = self._aguardar_registros("attempts", 2)
        self.assertTrue(any(row[:3] == [inverter["code"], "leitura", "falha"] for row in attempts))


if __name__ == "__main__":
    unittest.main()
