from collections import deque
from collections.abc import Callable
from threading import Lock

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse


class AccountManager:
    def __init__(
        self,
        serv: IAuthorizationSource | None,
        server_accounts_data: IAccountDataSource | None,
    ) -> None:
        self.server_auth_data: IAuthorizationSource | None = None
        self.server_accounts_data: IAccountDataSource | None = None
        self.exceptions_list: deque[OperationException] = deque()
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self.active_accounts: dict[str, Account] = {}
        self.init(serv, server_accounts_data)

    @staticmethod
    def get_encoded_password(password: str | None = None) -> str | None:
        return f"encoded_{password}" if password else None

    def init(
        self,
        auth_source: IAuthorizationSource | None,
        data_source: IAccountDataSource | None,
    ) -> None:
        if self.server_auth_data is not None or self.server_accounts_data is not None:
            raise OperationException(OperationResponse.ALREADY_INITIATED_RESPONSE)
        if auth_source is None or data_source is None:
            raise OperationException(OperationResponse.NULL_ARGUMENT_EXCEPTION)
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source

    def _authenticate(
        self,
        login: str | None,
        password: str | None,
        operation: Callable[[str, str], OperationResponse],
        duplicate_code: int,
    ) -> Account | None:
        if not login or not password:
            self.register_exception(
                OperationException(OperationResponse.NULL_ARGUMENT_EXCEPTION)
            )
            return None
        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if active_account is not None:
                self.register_exception(
                    OperationException(
                        OperationResponse(duplicate_code, active_account.active_session)
                    )
                )
                return None
            hashed = self.get_encoded_password(password)
            if hashed is None:
                self.register_exception(
                    OperationException(OperationResponse.ENCODING_ERROR_RESPONSE)
                )
                return None
            response = operation(login, hashed)
            return self._save_account(login, response)

    def _save_account(self, login: str, response: OperationResponse) -> Account | None:
        if response.code == OperationResponse.SUCCEED and isinstance(
            response.body, Account
        ):
            self.active_accounts[login] = response.body
            return response.body
        self.register_exception(OperationException(response))
        return None

    def register(self, login: str | None, password: str | None) -> Account | None:
        return self._authenticate(
            login, password, self.call_register, OperationResponse.ALREADY_INITIATED
        )

    def login(self, login: str | None, password: str | None) -> Account | None:
        return self._authenticate(
            login, password, self.call_login, OperationResponse.ALREADY_LOGGED
        )

    def _session_response(
        self, response: OperationResponse, login: str, error_codes: set[int]
    ) -> OperationResponse:
        if response.code in error_codes:
            return response
        if response.code == OperationResponse.SUCCEED and type(response.body) is int:
            account = Account(login)
            account.active_session = response.body
            account.init_data_storage(self.server_accounts_data)
            return OperationResponse(OperationResponse.SUCCEED, account)
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def call_register(self, login: str, password: str) -> OperationResponse:
        if self.server_auth_data is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        return self._session_response(
            self.server_auth_data.register(login, password),
            login,
            {
                OperationResponse.CONNECTION_ERROR,
                OperationResponse.UNDEFINED_ERROR,
                OperationResponse.ALREADY_LOGGED,
                OperationResponse.ALREADY_INITIATED,
            },
        )

    def call_login(self, login: str, password: str) -> OperationResponse:
        if self.server_auth_data is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        return self._session_response(
            self.server_auth_data.login(login, password),
            login,
            {
                OperationResponse.CONNECTION_ERROR,
                OperationResponse.UNDEFINED_ERROR,
                OperationResponse.NO_USER_INCORRECT_PASSWORD,
                OperationResponse.ALREADY_LOGGED,
            },
        )

    def call_logout(self, account: Account) -> OperationResponse:
        if self.server_auth_data is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        session = account.get_active_session()
        if session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE
        response = self.server_auth_data.logout(account.get_login(), session)
        if response.code in {
            OperationResponse.SUCCEED,
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
            OperationResponse.NOT_LOGGED,
            OperationResponse.INCORRECT_SESSION,
        }:
            return response
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def logout(self, account: Account | None) -> bool:
        if account is None or not account.get_login():
            self.register_exception(
                OperationException(OperationResponse.NULL_ARGUMENT_EXCEPTION)
            )
            return False
        with self.accounts_lock:
            active_account = self.active_accounts.get(account.get_login())
            if active_account is None:
                self.register_exception(
                    OperationException(OperationResponse.NOT_LOGGED_RESPONSE)
                )
                return False
            response = self.call_logout(active_account)
            if response.code == OperationResponse.SUCCEED:
                del self.active_accounts[account.get_login()]
                active_account.active_session = None
                return True
            self.register_exception(OperationException(response))
            return False

    def register_exception(self, exception: OperationException) -> None:
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> list[OperationException]:
        with self.exceptions_lock:
            return list(self.exceptions_list)
