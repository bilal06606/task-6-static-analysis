import base64
from unittest import mock

import pytest
import requests

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse
from ru.hse.client.AccountManager import AccountManager
from ru.hse.client.ApiClient import ApiClient
from ru.hse.client.Client import Client


@pytest.mark.parametrize("body", [None, "text|with|pipes", 0, -7, 2**63 - 1, 0.0, 12.5])
def test_response_round_trip(body):
    response = OperationResponse(OperationResponse.SUCCEED, body)
    restored = OperationResponse.from_string(response.to_result_string())
    assert restored.code == response.code
    assert restored.body == body
    assert type(restored.body) is type(body)


def test_nested_response_and_exception_string():
    inner = OperationResponse(OperationResponse.NO_MONEY, 12.5)
    outer = OperationResponse(OperationResponse.INCORRECT_RESPONSE, inner)
    restored = OperationResponse.from_string(outer.to_result_string())
    assert isinstance(restored.body, OperationResponse)
    assert restored.body.code == inner.code
    assert restored.body.body == 12.5
    error = OperationException(outer)
    assert error.to_result_string() == outer.to_result_string()
    assert str(error) == "INCORRECT RESPONSE[NOT ENOUGH MONEYS ON BALANCE[12.5]]"


@pytest.mark.parametrize(
    "wire", ["", "abc", "-1", "0|2", "0|9|x", "0|2|%%%", "0|2|eA=="]
)
def test_malformed_response(wire):
    response = OperationResponse.from_string(wire)
    assert response.code == OperationResponse.UNDEFINED_ERROR
    assert response.body == wire


def test_reject_arbitrary_serialized_objects():
    with pytest.raises(TypeError):
        OperationResponse(0, {"unexpected": "object"}).to_result_string()
    payload = base64.b64encode(b"\xac\xed\x00\x05unknown class").decode("ascii")
    assert (
        OperationResponse.from_string("0|2|" + payload).code
        == OperationResponse.UNDEFINED_ERROR
    )


@pytest.mark.parametrize("value", [1, 1.5])
def test_java_serialization_reference(value):
    # Golden output from Java ObjectOutputStream; independent of the Python codec.
    wire = {
        int: "rO0ABXNyAA5qYXZhLmxhbmcuTG9uZzuL5JDMjyPfAgABSgAFdmFsdWV4cgAQamF2YS5sYW5nLk51bWJlcoaslR0LlOCLAgAAeHAAAAAAAAAAAQ==",
        float: "rO0ABXNyABBqYXZhLmxhbmcuRG91YmxlgLPCSilr+wQCAAFEAAV2YWx1ZXhyABBqYXZhLmxhbmcuTnVtYmVyhqyVHQuU4IsCAAB4cD/4AAAAAAAA",
    }[type(value)]
    response = OperationResponse.from_string("0|2|" + wire)
    assert response.body == value
    assert OperationResponse(0, value).to_result_string() == "0|2|" + wire


@pytest.mark.parametrize(
    "response",
    [
        OperationResponse.ACCOUNT_MANAGER_RESPONSE,
        OperationResponse.NO_USER_INCORRECT_PASSWORD_RESPONSE,
        OperationResponse.UNDEFINED_ERROR_RESPONSE,
        OperationResponse.NOT_LOGGED_RESPONSE,
        OperationResponse.INCORRECT_SESSION_RESPONSE,
        OperationResponse.SUCCEED_RESPONSE,
        OperationResponse.NO_MONEY_RESPONSE,
        OperationResponse.ENCODING_ERROR_RESPONSE,
        OperationResponse.ALREADY_INITIATED_RESPONSE,
        OperationResponse.NULL_ARGUMENT_EXCEPTION,
        OperationResponse.CONNECTION_ERROR_RESPONSE,
    ],
)
def test_public_response_constants(response):
    assert (
        OperationResponse.from_string(response.to_result_string()).code == response.code
    )


def test_zero_session_and_logout_invalidation():
    auth = mock.create_autospec(IAuthorizationSource)
    data = mock.create_autospec(IAccountDataSource)
    auth.register.return_value = OperationResponse(0, 0)
    auth.logout.return_value = OperationResponse.SUCCEED_RESPONSE
    client = Client(auth, data)
    account = client.register("user", "somePassword")
    assert account.active_session == 0
    auth.register.assert_called_once_with("user", "encoded_somePassword")
    assert client.get_account_manager().active_accounts["user"] is account
    assert client.logout(account)
    auth.logout.assert_called_once_with("user", 0)
    assert account.active_session is None
    assert account.get_balance().code == OperationResponse.NOT_LOGGED
    data.get_balance.assert_not_called()


@pytest.mark.parametrize("body", [None, True, 1.0, "session"])
def test_invalid_session_body(body):
    auth = mock.create_autospec(IAuthorizationSource)
    auth.login.return_value = OperationResponse(0, body)
    manager = AccountManager(auth, mock.create_autospec(IAccountDataSource))
    assert manager.login("user", "somePassword") is None
    assert (
        manager.get_exceptions()[-1].response.code
        == OperationResponse.INCORRECT_RESPONSE
    )


def test_reinitialization():
    auth = mock.create_autospec(IAuthorizationSource)
    data = mock.create_autospec(IAccountDataSource)
    manager = AccountManager(auth, data)
    with pytest.raises(OperationException) as error:
        manager.init(auth, data)
    assert error.value.response.code == OperationResponse.ALREADY_INITIATED


@pytest.mark.parametrize(
    "code", [OperationResponse.INCORRECT_SESSION, OperationResponse.NOT_LOGGED]
)
def test_deposit_session_errors(code):
    data = mock.create_autospec(IAccountDataSource)
    data.deposit.return_value = OperationResponse(code)
    account = Account("user")
    account.active_session = 0
    account.init_data_storage(data)
    with pytest.raises(OperationException) as error:
        Client.deposit(account, 10.0)
    assert error.value.response.code == code


@pytest.mark.parametrize(
    "method",
    [
        Client.get_balance,
        lambda a: Client.deposit(a, 1.0),
        lambda a: Client.withdraw(a, 1.0),
    ],
)
def test_null_account(method):
    with pytest.raises(OperationException) as error:
        method(None)
    assert error.value.response.code == OperationResponse.NULL_ARGUMENT


@pytest.mark.parametrize(
    "method,args,path,data",
    [
        (
            "register",
            ("user", "pass"),
            "/register",
            {"login": "user", "password": "pass"},
        ),
        ("login", ("user", "pass"), "/login", {"login": "user", "password": "pass"}),
        ("logout", ("user", 0), "/account/logout", {"login": "user", "session": 0}),
        (
            "get_balance",
            ("user", 0),
            "/account/balance",
            {"login": "user", "session": 0},
        ),
        (
            "deposit",
            ("user", 0, 2.0),
            "/account/deposit",
            {"login": "user", "session": 0, "amount": 2.0},
        ),
        (
            "withdraw",
            ("user", 0, 2.0),
            "/account/withdraw",
            {"login": "user", "session": 0, "amount": 2.0},
        ),
    ],
)
def test_api_requests(method, args, path, data):
    with mock.patch("ru.hse.client.ApiClient.requests.post") as post:
        post.return_value.text = "0"
        result = getattr(ApiClient("https://example.com/"), method)(*args)
        assert result.code == 0
        post.assert_called_once_with(
            "https://example.com" + path, json=data, timeout=10
        )
        post.return_value.raise_for_status.assert_called_once_with()


@pytest.mark.parametrize(
    "error,code",
    [
        (requests.ConnectionError(), 11),
        (requests.Timeout(), 11),
        (requests.HTTPError(), 5),
    ],
)
def test_api_network_errors(error, code):
    with mock.patch("ru.hse.client.ApiClient.requests.post", side_effect=error):
        assert ApiClient("https://example.com").get_balance("user", 0).code == code


def test_ping_retries():
    api = ApiClient("http://localhost:7000")
    with mock.patch("ru.hse.client.ApiClient.socket.create_connection") as connect:
        connect.side_effect = [OSError(), mock.MagicMock()]
        assert api.ping("http://localhost:7000", 2)
        assert connect.call_count == 2
        connect.assert_called_with(("localhost", 7000), timeout=1)
    with mock.patch(
        "ru.hse.client.ApiClient.socket.create_connection", side_effect=OSError()
    ):
        assert not api.ping("http://localhost:7000", 2)
    assert not api.ping("", 1)
    assert not api.ping("localhost", 0)
