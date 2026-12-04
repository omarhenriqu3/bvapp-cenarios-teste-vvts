"""
UC011 - Distinção entre eventos semelhantes e ocorrências em tempos diferentes

Objetivo: Verificar que eventos aparentemente duplicados não sejam descartados sem verificar se são ocorrências distintas no tempo.

Requisitos:
- Feature 23879 - Coleta automática de eventos; CA 24843.

Ator:
- Sistema BVapp (processo automático)

Pré-condições:
- O inversor pode emitir dois eventos com os mesmos campos descritivos e timestamps distintos; ocorrências com a mesma identificação, tipo e descrição são duplicadas se separadas por menos de 60 segundos.

Dados de teste:
- INV-01; Usina Solar Alfa; 03/2026; dois eventos com mesmo tipo e descrição e timestamps de ocorrência diferentes.

Resultado esperado (resumo):
- O sistema verifica se eventos aparentemente duplicados são ocorrências distintas no tempo antes de descartá-los.

Autor: Omar Henrique
"""

import os
import unittest
from datetime import timedelta

from faker import Faker
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from specs.tests.support import TelemetryActions, create_driver, REFERENCE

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


class UC011FunctionalTest(TelemetryActions, unittest.TestCase):
    """Cenários funcionais de UC011 pelo navegador."""

    routes = ROUTES
    locators = LOCATORS

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = Faker("pt_BR")
        if seed := os.getenv("BVAPP_FAKER_SEED"):
            cls.fake.seed_instance(int(seed) + 11)

    def setUp(self) -> None:
        self.driver = build_driver()
        self.wait = WebDriverWait(self.driver, WAIT_TIMEOUT)

    def tearDown(self) -> None:
        self.driver.quit()

    def _verificar_ocorrencias_distintas(self):
        inverter = self._gerar_inversor()
        first = REFERENCE - timedelta(hours=1)
        second = REFERENCE
        description = self.fake.sentence()
        occurrences = [{"occurred_at": t.isoformat(), "kind": "alarme", "description": description, "severity": "Alerta"}
                       for t in (first, second)]
        inverter["events"] = occurrences
        self._publicar_fonte(inverter)
        self._registros("eventos", inverter)
        rows = self._aguardar_registros("events", 2)
        self.assertEqual(rows, [[inverter["code"], inverter["plant"], occurrence["occurred_at"],
                                "Alarme", occurrence["description"], "Alerta"] for occurrence in occurrences])

    def test_fp_manter_ocorrencias_distintas(self):
        """Consulta os dois eventos semelhantes emitidos em horários diferentes."""
        self._verificar_ocorrencias_distintas()

    def test_a1_distinguir_horarios(self):
        """Confere os dois horários para eventos de mesmo tipo e descrição."""
        self._verificar_ocorrencias_distintas()

    def test_rn1_verificar_ocorrencia_antes_do_descarte(self):
        """Verifica que a comparação considera o momento de ocorrência."""
        self._verificar_ocorrencias_distintas()

    def test_a2_mesmo_timestamp(self):
        """Descarta uma ocorrência idêntica no mesmo segundo."""
        self._verificar_janela_duplicidade(offset=0)

    def test_a3_timestamps_proximos(self):
        """Descarta a duplicata aos 59 s e preserva a ocorrência aos 60 s."""
        self._verificar_janela_duplicidade(offset=59)

    def _verificar_janela_duplicidade(self, *, offset):
        inverter = self._gerar_inversor()
        description = self.fake.sentence()
        inverter["events"] = [
            {"occurred_at": (REFERENCE + timedelta(seconds=seconds)).isoformat(),
             "kind": "alarme", "description": description, "severity": "Alerta"}
            for seconds in (0, offset, 60)
        ]
        self._publicar_fonte(inverter)
        self._registros("eventos", inverter)
        rows = self._aguardar_registros("events", 2)
        self.assertEqual([row[2] for row in rows],
                         [REFERENCE.isoformat(), (REFERENCE + timedelta(seconds=60)).isoformat()])


if __name__ == "__main__":
    unittest.main()
