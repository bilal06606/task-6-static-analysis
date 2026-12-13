import os
import shutil
import time
from pathlib import Path
from subprocess import PIPE, STDOUT, Popen, TimeoutExpired
from uuid import uuid4

import pytest

from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse
from ru.hse.client.Client import Client


@pytest.fixture(scope="module")
def server_for_tests(tmp_path_factory):
    server_url = os.getenv("SERVER_URL")
    if server_url:
        yield server_url
        return

    java = shutil.which("java")
    if java is None:
        raise RuntimeError("Java 21 is required to run system tests")
    server_dir = Path(__file__).resolve().parents[4] / "server"
    log_path = tmp_path_factory.mktemp("server") / "server.log"
    with log_path.open("w", encoding="utf-8") as log:
        process = Popen(
            [java, "-jar", "HomeTask04Java.jar"],
            cwd=server_dir,
            stdin=PIPE,
            stdout=log,
            stderr=STDOUT,
            text=True,
        )
        try:
            _wait_server(process, log_path)
            yield "http://127.0.0.1:7000"
        finally:
            if process.poll() is None:
                _stop_server(process)


def _wait_server(process, log_path):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(log_path.read_text(encoding="utf-8", errors="replace"))
        output = log_path.read_text(encoding="utf-8", errors="replace")
        if "Server is running on http://localhost:7000" in output:
            return
        time.sleep(0.1)
    raise RuntimeError(
        "Server did not start: "
        + log_path.read_text(encoding="utf-8", errors="replace")
    )


def _stop_server(process):
    if process.stdin is not None:
        try:
            process.stdin.write("stop\n")
            process.stdin.flush()
        except OSError:
            process.terminate()
    try:
        process.wait(timeout=5)
    except TimeoutExpired:
        process.kill()
        process.wait(timeout=3)


@pytest.fixture
def client(server_for_tests):
    return Client(server_for_tests)


class TestServerClientSystem:
    def test_client_register_success(self, client):
        account = client.register(f"register_{uuid4().hex}", "somePassword")
        assert account is not None
        assert account.active_session is not None
        assert client.logout(account)

    def test_client_login_success(self, client):
        login = f"relogin_{uuid4().hex}"
        account = client.register(login, "somePassword")
        client.logout(account)
        account = client.login(login, "somePassword")
        assert account.active_session is not None
        assert client.logout(account)

    def test_balance_operations(self, client):
        account = client.register(f"balance_{uuid4().hex}", "somePassword")
        assert client.get_balance(account) == 0.0
        assert client.deposit(account, 100.0) == 100.0
        assert client.withdraw(account, 40.0) == 60.0
        with pytest.raises(OperationException) as error:
            client.withdraw(account, 100.0)
        assert error.value.response.code == OperationResponse.NO_MONEY
        assert error.value.response.body == 60.0
        assert client.get_balance(account) == 60.0
        assert client.logout(account)
        with pytest.raises(OperationException) as error:
            client.get_balance(account)
        assert error.value.response.code == OperationResponse.NOT_LOGGED
