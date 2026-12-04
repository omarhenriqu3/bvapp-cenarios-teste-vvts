"""
UC010 - Captura e persistência automática de evento com dados do inversor

Objetivo: Verificar a captura e o registro automático de eventos emitidos pelos inversores com os dados exigidos.

Requisitos:
- Feature 23879 - Coleta automática de eventos; CAs 24841, 24842 e 28869.

Ator:
- Sistema BVapp (processo automático)

Pré-condições:
- INV-01 está associado à Usina Solar Alfa; a captura ocorre a cada 15 minutos.

Dados de teste:
- INV-01; Usina Solar Alfa; 03/2026; evento de teste emitido pelo inversor; tipo, descrição e timestamp conforme fonte do evento; tipo e severidade no catálogo da versão 1.0.

Resultado esperado (resumo):
- Os eventos são capturados sem intervenção manual e registrados com ID do inversor, usina, timestamp de ocorrência, tipo, descrição e severidade; os eventos obtidos com sucesso são persistidos.

Autor: Omar Henrique

Dúvidas para os stakeholders:
- D11
- D14
"""

import os
import unittest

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


class UC010FunctionalTest(TelemetryActions, unittest.TestCase):
    """Cenários funcionais de UC010 pelo navegador."""

    routes = ROUTES
    locators = LOCATORS

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = Faker("pt_BR")
        if seed := os.getenv("BVAPP_FAKER_SEED"):
            cls.fake.seed_instance(int(seed) + 10)

    def setUp(self) -> None:
        self.driver = build_driver()
        self.wait = WebDriverWait(self.driver, WAIT_TIMEOUT)

    def tearDown(self) -> None:
        self.driver.quit()

    def _verificar_evento(self):
        inverter = self._gerar_inversor()
        event = {"occurred_at": REFERENCE.isoformat(), "kind": "alarme", "severity": "Alerta", "description": self.fake.sentence()}
        inverter["events"].append(event)
        self._publicar_fonte(inverter)
        self._registros("eventos", inverter)
        row, = self._aguardar_registros("events", 1)
        self.assertEqual(row, [inverter["code"], inverter["plant"], event["occurred_at"],
                               "Alarme", event["description"], event["severity"]])
        self.driver.refresh()
        self.assertEqual(self._aguardar_registros("events", 1), [row])

    def test_fp_capturar_evento_emitido(self):
        """Emite um evento pela fonte e consulta o registro obtido automaticamente."""
        self._verificar_evento()

    def test_rn1_capturar_sem_acao_manual(self):
        """Confere que o coletor registra o evento sem comando de coleta pela interface."""
        self._verificar_evento()

    def test_rn2_exibir_dados_do_evento(self):
        """Compara os seis campos exibidos com os dados da ocorrência e do inversor."""
        self._verificar_evento()

    def test_rn3_persistir_evento(self):
        """Confere a persistência do evento em nova consulta à aplicação."""
        self._verificar_evento()

    def test_a1_dados_incompletos(self):
        """Uma ocorrência incompleta gera diagnóstico, sem entrar na listagem."""
        inverter = self._gerar_inversor()
        inverter["events"] = [{"occurred_at": REFERENCE.isoformat(), "kind": "aviso",
                               "description": "Sem severidade"}]
        self._publicar_fonte(inverter)
        self._registros("eventos", inverter)
        attempts = self._aguardar_registros("attempts", 2)
        self.assertEqual(attempts[-1][1:3], ["eventos", "falha"])
        self.assertTrue(attempts[-1][5].strip())
        self.assertEqual(self.driver.find_elements(*LOCATORS["events"]), [])

    def test_a2_severidade(self):
        """Exibe a severidade e o tipo informados pela fonte."""
        inverter = self._gerar_inversor()
        for kind, severity in (("alarme", "Alerta"), ("aviso", "Informação"), ("falha", "Crítico")):
            inverter["events"].append({
                "occurred_at": REFERENCE.isoformat(), "kind": kind,
                "description": self.fake.sentence(), "severity": severity,
            })
        self._publicar_fonte(inverter)
        self._registros("eventos", inverter)
        rows = self._aguardar_registros("events", 3)
        self.assertEqual({(row[3], row[-1]) for row in rows},
                         {("Alarme", "Alerta"), ("Aviso", "Informação"), ("Falha", "Crítico")})

    def test_a3_sobreposicao_dos_criterios(self):
        """Captura e persistência mantêm uma ocorrência após duas coletas do mesmo feed."""
        inverter = self._gerar_inversor()
        inverter["events"] = [{"occurred_at": REFERENCE.isoformat(), "kind": "aviso",
                               "description": "Inversor iniciado", "severity": "Informação"}]
        self._publicar_fonte(inverter)
        self._registros("eventos", inverter)
        first = self._aguardar_registros("events", 1)
        self._avancar_relogio(inverter, seconds=15 * 60)
        self._registros("eventos", inverter)
        self._aguardar_registros("attempts", 4)
        self.assertEqual(self._aguardar_registros("events", 1), first)


if __name__ == "__main__":
    unittest.main()
