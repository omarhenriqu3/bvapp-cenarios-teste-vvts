"""
UC001 - Coleta automática dos inversores ativos a cada 15 minutos

Objetivo: Verificar a coleta automática dos dados dos inversores ativos no intervalo definido.

Requisitos:
- Feature 23817 - Coleta automática de dados; CA 24962.

Ator:
- Sistema BVapp (processo automático)

Pré-condições:
- INV-01, INV-02 e INV-03 estão cadastrados; quais estão ativos deve ser definido pelos stakeholders (D01).

Dados de teste:
- Usina Solar Alfa: INV-01 e INV-02; Usina Solar Beta: INV-03; ciclo de referência 03/2026.

Resultado esperado (resumo):
- O sistema coleta, sem intervenção do usuário, os dados dos inversores definidos como ativos a cada 15 minutos.

Autor: Omar Henrique

Dúvidas para os stakeholders:
- D01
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


class UC001FunctionalTest(TelemetryActions, unittest.TestCase):
    """Cenários funcionais de UC001 pelo navegador."""

    routes = ROUTES
    locators = LOCATORS

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = Faker("pt_BR")
        if seed := os.getenv("BVAPP_FAKER_SEED"):
            cls.fake.seed_instance(int(seed) + 1)

    def setUp(self) -> None:
        self.driver = build_driver()
        self.wait = WebDriverWait(self.driver, WAIT_TIMEOUT)

    def tearDown(self) -> None:
        self.driver.quit()

    def _verificar_ciclos_automaticos(self):
        ativos = [self._gerar_inversor(), self._gerar_inversor("INV-02")]
        inativo = self._gerar_inversor("INV-03", "Solar Beta", active=False)
        self._publicar_fonte(*ativos, inativo)
        for inverter in ativos:
            self._registros("medicoes", inverter)
            primeiro = self._aguardar_registros("readings", 1)
            self.assertEqual(len(primeiro), 1)
            self.assertEqual(primeiro[0][:5], [inverter["code"], inverter["plant"],
            self._hora_da_medicao(inverter), inverter["power"], inverter["energy"],
        ])
        for inverter in ativos:
            self._avancar_relogio(inverter, seconds=15 * 60 - 1)

        # A primeira leitura deste inversor comprova que o coletor já consultou
        # o inventário atualizado com o relógio dos inversores anteriores.
        controle = self._gerar_inversor("INV-CONTROLE")
        self._publicar_fonte(controle)
        self._registros("medicoes", controle)
        self._aguardar_registros("readings", 1)

        for inverter in ativos:
            self._registros("medicoes", inverter)
            linhas = self._aguardar_registros("readings", 1)
            self.assertEqual(len(linhas), 1, "O inversor foi coletado antes de completar 15 minutos.")
            self._avancar_relogio(inverter, seconds=1)
            linhas = self._aguardar_registros("readings", 2)
            self.assertEqual(len(linhas), 2)
            self.assertEqual(linhas[1][2], self._hora_da_medicao(inverter))
            self.assertEqual(datetime.fromisoformat(linhas[1][2]) - datetime.fromisoformat(linhas[0][2]),
                             timedelta(minutes=15))
        self._registros("medicoes", inativo)
        self.assertEqual(self.driver.find_elements(*LOCATORS["readings"]), [])

    def test_fp_coletar_inversores_ativos(self):
        """Consulta dois ciclos automáticos para todos os inversores ativos."""
        self._verificar_ciclos_automaticos()

    def test_rn1_respeitar_intervalo(self):
        """Verifica 15 minutos entre as coletas sem ação de coleta na interface."""
        self._verificar_ciclos_automaticos()

    def test_a1_inversor_sem_classificacao(self):
        """Só coleta quando o inventário confirma que o inversor está ativo."""
        inverter = self._gerar_inversor(active=None)
        control = self._gerar_inversor("INV-CONTROLE")
        self._publicar_fonte(inverter, control)
        self._registros("medicoes", control)
        self._aguardar_registros("readings", 1)
        self._registros("medicoes", inverter)
        self.assertEqual(self.driver.find_elements(*LOCATORS["attempts"]), [])
        self.assertEqual(self.driver.find_elements(*LOCATORS["readings"]), [])

    def test_a2_nenhum_inversor_ativo(self):
        """Um inversor inativo permanece sem leituras e sem tentativas."""
        inverter = self._gerar_inversor(active=False)
        self._publicar_fonte(inverter)
        self._registros("medicoes", inverter)
        self.assertEqual(self.driver.find_elements(*LOCATORS["attempts"]), [])
        self.assertEqual(self.driver.find_elements(*LOCATORS["readings"]), [])


if __name__ == "__main__":
    unittest.main()
