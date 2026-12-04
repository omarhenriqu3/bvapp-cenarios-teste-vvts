"""Executa a suíte funcional com servidor, SQLite, JSON e fonte locais descartáveis."""
import os
import socket
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
from urllib.request import urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def available_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_until_ready(url, process):
    deadline = monotonic() + 15
    pause = Event()
    while monotonic() < deadline and process.poll() is None:
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            pause.wait(0.15)
    raise RuntimeError(f"Serviço indisponível: {url}")


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main():
    env = os.environ.copy()
    for key in ("no_proxy", "NO_PROXY"):
        env[key] = ",".join(filter(None, (env.get(key), "127.0.0.1", "localhost")))
    web_port, simulator_port = available_port(), available_port()
    while simulator_port == web_port:
        simulator_port = available_port()
    app_url = f"http://127.0.0.1:{web_port}"
    simulator_url = f"http://127.0.0.1:{simulator_port}"

    with TemporaryDirectory(prefix="bvapp-testes-") as temp, ExitStack() as stack:
        logs = {}
        env.update(
            BVAPP_DATABASE=str(Path(temp) / "test.sqlite3"),
            BVAPP_INVOICE_FILE=str(Path(temp) / "faturas.json"),
            BVAPP_SECRET_KEY=uuid4().hex,
            BVAPP_DEMO_PASSWORD=uuid4().hex,
            BVAPP_SIMULATOR_URL=simulator_url,
            APP_BASE_URL=app_url,
        )

        def start(name, *args):
            logs[name] = Path(temp) / f"{name}.log"
            log = stack.enter_context(logs[name].open("w"))
            process = subprocess.Popen([sys.executable, *args], cwd=ROOT, env=env, stdout=log, stderr=log)
            stack.callback(stop, process)
            return process

        def manage(*args):
            subprocess.run([sys.executable, "manage.py", *args], cwd=ROOT, env=env, check=True)

        try:
            manage("migrate", "--noinput", "--verbosity", "0")
            manage("preparar_demo")
            simulator = start("simulador", "tools/simular_inversores.py", "--port", str(simulator_port))
            web = start("django", "manage.py", "runserver", f"127.0.0.1:{web_port}", "--noreload")
            wait_until_ready(f"{simulator_url}/health", simulator)
            wait_until_ready(app_url, web)
            worker = start("coletor", "manage.py", "coletar_inversores", "--relogio-da-fonte", "--poll", "0.2")
            command = ["bash", str(ROOT / "specs/tests/run_tests.sh"), *sys.argv[1:]]
            result = subprocess.run(command, cwd=ROOT, env=env).returncode
            if worker.poll() is not None:
                raise RuntimeError("O coletor encerrou durante a suíte.")
            if result == 0:
                return 0
        except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
            print(error, file=sys.stderr)
            result = 2
        for name, log in logs.items():
            print(f"\nÚltimas linhas de {name}:", file=sys.stderr)
            print("\n".join(log.read_text().splitlines()[-15:]), file=sys.stderr)
        return result


if __name__ == "__main__":
    raise SystemExit(main())
