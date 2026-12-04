"""
UC012 - Verificação da comunicação e registro de falha na coleta de eventos

Objetivo: Verificar a validação da comunicação antes da coleta e o registro de falha de comunicação durante a coleta.

Requisitos:
- Feature 23879 - Coleta automática de eventos; CAs 28867 e 28868.

Ator:
- Sistema BVapp (processo automático)

Pré-condições:
- INV-03 está associado à Usina Solar Beta; a consulta do feed depende de uma validação bem-sucedida. O timeout próprio da sondagem permanece em aberto.

Dados de teste:
- INV-03; Usina Solar Beta; período 03/2026; estados de comunicação disponível e falha simulada.

Resultado esperado (resumo):
- O sistema valida a comunicação antes de iniciar a coleta e registra suas falhas, com inversor, data, hora e motivo.

Autor: Omar Henrique

Dúvidas para os stakeholders:
- D13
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


class UC012FunctionalTest(TelemetryActions, unittest.TestCase):
    """Cenários funcionais de UC012 pelo navegador."""

    routes = ROUTES
    locators = LOCATORS

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = Faker("pt_BR")
        if seed := os.getenv("BVAPP_FAKER_SEED"):
            cls.fake.seed_instance(int(seed) + 12)

    def setUp(self) -> None:
        self.driver = build_driver()
        self.wait = WebDriverWait(self.driver, WAIT_TIMEOUT)

    def tearDown(self) -> None:
        self.driver.quit()

    def _verificar_fluxo_comunicacao(self, *, check_initial=True):
        inverter = self._gerar_inversor("INV-03", "Solar Beta")
        self._publicar_fonte(inverter)
        self._registros("eventos", inverter)
        attempts = self._aguardar_registros("attempts", 2)
        if check_initial:
            self.assertEqual([row[:4] for row in attempts],
                             [[inverter["code"], phase, status, inverter["now"]]
                              for phase, status in (("sondagem", "ok"), ("eventos", "ok"))])
        self._avancar_relogio(inverter, seconds=15 * 60, mode="event_failure")
        self._registros("eventos", inverter)
        attempts = self._aguardar_registros("attempts", 4)
        self.assertEqual([row[:4] for row in attempts[2:]],
                         [[inverter["code"], phase, status, inverter["now"]]
                          for phase, status in (("sondagem", "ok"), ("eventos", "falha"))])

    def test_fp_validar_comunicacao_e_registrar_falha(self):
        """Observa uma coleta bem-sucedida e outra com falha após a validação."""
        self._verificar_fluxo_comunicacao()

    def test_a2_registrar_falha_durante_coleta(self):
        """Registra falha na etapa de eventos mesmo após a sondagem bem-sucedida."""
        self._verificar_fluxo_comunicacao(check_initial=False)

    def test_rn1_sondar_antes_de_coletar(self):
        """Confere a ordem registrada de validação e início da coleta de eventos."""
        self._verificar_fluxo_comunicacao()

    def test_rn2_registrar_falha_de_comunicacao(self):
        """Confere a falha de comunicação associada a INV-03 na consulta de tentativas."""
        self._verificar_fluxo_comunicacao(check_initial=False)

    def test_a1_falha_na_validacao_previa(self):
        """Registra inversor, data e motivo sem iniciar a consulta ao feed."""
        inverter = self._gerar_inversor("INV-03", "Solar Beta", mode="offline")
        inverter["events"] = [{"occurred_at": inverter["now"], "kind": "falha",
                               "description": self.fake.sentence(), "severity": "Crítico"}]
        self._publicar_fonte(inverter)
        self._registros("eventos", inverter)
        rows = self._aguardar_registros("attempts", 1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][:4], [inverter["code"], "sondagem", "falha", inverter["now"]])
        self.assertTrue(rows[0][5].strip())
        self.assertEqual(rows[0][6], inverter["now"])
        self.assertEqual(self.driver.find_elements(*LOCATORS["events"]), [])

    def test_a3_timeout_da_comunicacao(self):
        """Registra o timeout da sondagem e adia a coleta para o próximo ciclo."""
        inverter = self._gerar_inversor("INV-03", mode="probe_timeout")
        self._publicar_fonte(inverter)
        self._registros("eventos", inverter)
        attempt, = self._aguardar_registros("attempts", 1)
        self.assertEqual(attempt[1:3], ["sondagem", "falha"])
        self.assertIn("Tempo limite", attempt[5])
        self._avancar_relogio(inverter, seconds=15 * 60, mode="online")
        self._registros("eventos", inverter)
        attempts = self._aguardar_registros("attempts", 3)
        self.assertEqual([row[1:3] for row in attempts[1:]], [["sondagem", "ok"], ["eventos", "ok"]])


if __name__ == "__main__":
    unittest.main()
