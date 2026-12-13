from typing import NoReturn

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse
from ru.hse.client.AccountManager import AccountManager
from ru.hse.client.ApiClient import ApiClient


class Client:
    def __init__(
        self,
        auth_source: IAuthorizationSource | str | None,
        data_source: IAccountDataSource | None = None,
    ) -> None:
        if isinstance(auth_source, str):
            base_api_client = ApiClient(auth_source)
            self.account_manager = AccountManager(base_api_client, base_api_client)
        else:
            self.account_manager = AccountManager(auth_source, data_source)

    def get_account_manager(self) -> AccountManager:
        return self.account_manager

    def _raise_latest_exception(self, previous_count: int) -> NoReturn:
        exceptions = self.account_manager.get_exceptions()[previous_count:]
        if exceptions:
            raise exceptions[-1]
        raise OperationException(OperationResponse.UNDEFINED_ERROR_RESPONSE)

    def register(self, login: str | None, password: str | None) -> Account:
        size = len(self.account_manager.get_exceptions())
        account = self.account_manager.register(login, password)
        if account is None:
            self._raise_latest_exception(size)
        return account

    def login(self, login: str | None, password: str | None) -> Account:
        size = len(self.account_manager.get_exceptions())
        account = self.account_manager.login(login, password)
        if account is None:
            self._raise_latest_exception(size)
        return account

    def logout(self, account: Account | None) -> bool:
        size = len(self.account_manager.get_exceptions())
        result = self.account_manager.logout(account)
        if not result:
            self._raise_latest_exception(size)
        return result

    @staticmethod
    def _balance_result(response: OperationResponse) -> float:
        if response.code == OperationResponse.SUCCEED and isinstance(
            response.body, float
        ):
            return response.body
        if response.code == OperationResponse.SUCCEED:
            response = OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)
        raise OperationException(response)

    @staticmethod
    def _require_account(account: Account | None) -> Account:
        if account is None:
            raise OperationException(OperationResponse.NULL_ARGUMENT_EXCEPTION)
        return account

    @staticmethod
    def get_balance(account: Account | None) -> float:
        return Client._balance_result(Client._require_account(account).get_balance())

    @staticmethod
    def withdraw(account: Account | None, amount: float) -> float:
        return Client._balance_result(Client._require_account(account).withdraw(amount))

    @staticmethod
    def deposit(account: Account | None, amount: float) -> float:
        return Client._balance_result(Client._require_account(account).deposit(amount))
