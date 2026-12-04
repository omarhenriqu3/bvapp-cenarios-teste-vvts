"""Operações de navegador compartilhadas pelos casos de uso BVapp."""
import json
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from urllib.request import Request, urlopen
from uuid import uuid4

from selenium import webdriver
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException, WebDriverException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select

SIMULATOR_URL = os.getenv("BVAPP_SIMULATOR_URL", "http://127.0.0.1:8765").rstrip("/")
DEMO_PASSWORD = os.getenv("BVAPP_DEMO_PASSWORD", "bvapp-apenas-local")
REFERENCE = datetime(2026, 3, 1, 13, tzinfo=timezone.utc)


def create_driver(browser, headless):
    if browser == "chrome":
        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument("--headless=new")
        if binary := os.getenv("SELENIUM_CHROME_BINARY"):
            options.binary_location = binary
        return webdriver.Chrome(options=options)
    if browser == "firefox":
        options = webdriver.FirefoxOptions()
        if headless:
            options.add_argument("-headless")
        return webdriver.Firefox(options=options)
    raise ValueError(f"Navegador inválido: {browser}")


class BrowserActions:
    def _wait_for_dom(self, condition, *, timeout=None, message=""):
        def during_navigation(driver):
            try:
                return condition(driver)
            except StaleElementReferenceException:
                return False
            except WebDriverException as error:
                # O ChromeDriver também pode reportar a troca do documento via CDP.
                if "Node with given id does not belong to the document" in (error.msg or ""):
                    return False
                raise

        wait = self.wait if timeout is None else type(self.wait)(self.driver, timeout)
        return wait.until(during_navigation, message)

    def _find(self, key):
        try:
            return self._wait_for_dom(EC.visibility_of_element_located(self.locators[key]))
        except TimeoutException:
            self.fail(f"Elemento {key!r} ausente em {self.driver.current_url} — {self.driver.title}")

    def _click(self, key):
        self._wait_for_dom(EC.element_to_be_clickable(self.locators[key])).click()

    def _fill_text(self, key, value):
        element = self._find(key)
        element.clear()
        if value != "":
            element.send_keys(str(value))

    def _select(self, key, value):
        Select(self._find(key)).select_by_visible_text(value)

    def _visit(self, name):
        self.driver.get(self.routes[name])

    def _aplicar_filtro(self, field, value):
        initial_url = self.driver.current_url
        self._fill_text(field, value)
        self._click("filter")
        self.wait.until(EC.url_changes(initial_url))
        self._find("table")

    def _message(self, key, expected):
        self._wait_for_dom(
            EC.text_to_be_present_in_element(self.locators[key], expected),
            message=f"Mensagem esperada em {key!r}: {expected!r}",
        )

    def _login(self, username):
        self._visit("login")
        self._fill_text("username", username)
        self._fill_text("password", DEMO_PASSWORD)
        login_url = self.driver.current_url
        self._click("login")
        self.wait.until(EC.url_changes(login_url))
        self._message("user", username)


class InvoiceActions(BrowserActions):
    _periodos_gerados = set()

    def _gerar_fatura(self):
        # Reserva períodos distintos na mesma execução, inclusive com semente fixa.
        while True:
            period = self.fake.date_between_dates(
                date_start=datetime(2000, 1, 1), date_end=datetime(2099, 12, 1)
            ).strftime("%Y-%m")
            if period not in self._periodos_gerados:
                self._periodos_gerados.add(period)
                break
        return {
            "plant": "Solar Alfa",
            "period": period,
            "injected": str(self.fake.random_int(800, 1800)),
            "consumed": str(self.fake.random_int(300, 600)),
            "credits": str(self.fake.random_int(100, 250)),
            "amount": str(self.fake.random_int(250, 900)),
        }

    def _preencher_fatura(self, data):
        self._select("plant", data["plant"])
        for field in ("period", "injected", "consumed", "credits", "amount"):
            self._fill_text(field, data[field])

    def _cadastrar(self, data):
        self._visit("cadastrar")
        self._preencher_fatura(data)
        self._click("save")

    def _linhas_periodo(self, period):
        self._visit("historico")
        self._aplicar_filtro("filter_period", period)
        return [row for row in self.driver.find_elements(*self.locators["rows"])
                if row.is_displayed() and row.get_dom_attribute("data-period") == period]

    def _verificar_fatura(self, data):
        rows = self._linhas_periodo(data["period"])
        self.assertEqual(len(rows), 1)
        cells = [cell.text for cell in rows[0].find_elements(*self.locators["cells"])]
        self.assertEqual(cells[:6], [
            data["plant"], data["period"], *(f"{Decimal(data[k]):.2f}" for k in
                                              ("injected", "consumed", "credits", "amount")),
        ])
        return rows[0]


class TelemetryActions(BrowserActions):
    def _gerar_inversor(self, prefix="INV-01", plant="Solar Alfa", **overrides):
        return {
            "code": f"{prefix}-{uuid4().hex[:12]}",
            "plant": plant,
            "mode": "online",
            "active": True,
            "value": str(self.fake.random_int(50, 2000)),
            "power": str(self.fake.random_int(5, 49)),
            "energy": str(self.fake.random_int(50, 2000)),
            "events": [],
            "now": REFERENCE.isoformat(),
            **overrides,
        }

    @staticmethod
    def _hora_da_medicao(inverter):
        offset = timezone(timedelta(hours=-3))
        return datetime.fromisoformat(inverter["now"]).astimezone(offset).isoformat(timespec="seconds")

    def _publicar_fonte(self, *fixtures):
        request = Request(f"{SIMULATOR_URL}/fixtures", data=json.dumps(fixtures).encode(),
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=5) as response:
            self.assertEqual(json.load(response)["updated"], len(fixtures))

    def _avancar_relogio(self, inverter, *, seconds, **fields):
        next_time = (datetime.fromisoformat(inverter["now"]) + timedelta(seconds=seconds)).isoformat()
        inverter.update(now=next_time, **fields)
        self._publicar_fonte(inverter)

    def _registros(self, page, inverter):
        self._visit(page)
        self._aplicar_filtro("filter_inverter", inverter["code"])

    def _aguardar_registros(self, table, minimum, *, timeout=None):
        def read_rows(driver):
            return [
                [cell.text for cell in row.find_elements(*self.locators["cells"])]
                for row in driver.find_elements(*self.locators[table]) if row.is_displayed()
            ]

        def expected_rows(driver):
            rows = read_rows(driver)
            if len(rows) >= minimum:
                return rows
            driver.refresh()
            return False

        return self._wait_for_dom(
            expected_rows, timeout=timeout, message=f"{minimum} linha(s) esperada(s) em {table}",
        )
