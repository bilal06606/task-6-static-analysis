from __future__ import annotations

import base64
import struct
from typing import ClassVar

# Java ObjectOutputStream descriptors for the two numeric protocol payloads.
_LONG_HEADER = bytes.fromhex(
    "aced00057372000e6a6176612e6c616e672e4c6f6e673b8be490cc8f23df"
    "0200014a000576616c7565787200106a6176612e6c616e672e4e756d626572"
    "86ac951d0b94e08b0200007870"
)
_DOUBLE_HEADER = bytes.fromhex(
    "aced0005737200106a6176612e6c616e672e446f75626c6580b3c24a296bfb04"
    "02000144000576616c7565787200106a6176612e6c616e672e4e756d626572"
    "86ac951d0b94e08b0200007870"
)


class OperationResponse:
    SUCCEED = 0
    ALREADY_LOGGED = 1
    NOT_LOGGED = 2
    NO_USER_INCORRECT_PASSWORD = 3
    INCORRECT_RESPONSE = 4
    UNDEFINED_ERROR = 5
    INCORRECT_SESSION = 6
    NO_MONEY = 7
    ENCODING_ERROR = 8
    ALREADY_INITIATED = 9
    NULL_ARGUMENT = 10
    CONNECTION_ERROR = 11

    ACCOUNT_MANAGER_RESPONSE: ClassVar[OperationResponse]
    NO_USER_INCORRECT_PASSWORD_RESPONSE: ClassVar[OperationResponse]
    UNDEFINED_ERROR_RESPONSE: ClassVar[OperationResponse]
    NOT_LOGGED_RESPONSE: ClassVar[OperationResponse]
    INCORRECT_SESSION_RESPONSE: ClassVar[OperationResponse]
    SUCCEED_RESPONSE: ClassVar[OperationResponse]
    NO_MONEY_RESPONSE: ClassVar[OperationResponse]
    ENCODING_ERROR_RESPONSE: ClassVar[OperationResponse]
    ALREADY_INITIATED_RESPONSE: ClassVar[OperationResponse]
    NULL_ARGUMENT_EXCEPTION: ClassVar[OperationResponse]
    CONNECTION_ERROR_RESPONSE: ClassVar[OperationResponse]

    def __init__(self, code: int, body: object = None) -> None:
        self.code = code
        self.body = body

    def to_result_string(self) -> str:
        prefix = str(self.code)
        if self.body is None:
            return prefix
        if isinstance(self.body, OperationResponse):
            return prefix + "|3|" + self.body.to_result_string()
        if isinstance(self.body, str):
            return prefix + "|1|" + self.body
        return prefix + "|2|" + self._response_to_string(self.body)

    @classmethod
    def from_string(cls, string: str) -> OperationResponse:
        try:
            parts = string.split("|", 2)
            code = int(parts[0])
            if code < 0:
                raise ValueError("Negative response code")
            if len(parts) == 1:
                return cls(code)
            return cls._parse_body(code, parts[1], parts[2])
        except (ValueError, IndexError, struct.error):
            return cls(cls.UNDEFINED_ERROR, string)

    @classmethod
    def _parse_body(cls, code: int, mode: str, body: str) -> OperationResponse:
        if mode == "1":
            return cls(code, body)
        if mode == "2":
            return cls(code, cls._response_from_string(body))
        if mode == "3":
            return cls(code, cls.from_string(body))
        raise ValueError("Unknown response mode")

    @classmethod
    def code_to_error_message(cls, code: int) -> str:
        messages = {
            cls.SUCCEED: "SUCCEED",
            cls.ALREADY_LOGGED: "ALREADY LOGGED OR REGISTERED",
            cls.NOT_LOGGED: "NOT LOGGED",
            cls.NO_USER_INCORRECT_PASSWORD: "INCORRECT PASSWORD OR NO SUCH USER",
            cls.INCORRECT_RESPONSE: "INCORRECT RESPONSE",
            cls.UNDEFINED_ERROR: "UNDEFINED ERROR",
            cls.INCORRECT_SESSION: "INCORRECT SESSION NUMBER",
            cls.NO_MONEY: "NOT ENOUGH MONEYS ON BALANCE",
            cls.ENCODING_ERROR: "ENCODING CANNOT BE MADE",
            cls.ALREADY_INITIATED: "ACCOUNT WAS ALREADY INITIATED",
            cls.NULL_ARGUMENT: "Null argument is prohibited",
            cls.CONNECTION_ERROR: "No connection to server",
        }
        return messages.get(code, f"CODE_{code}")

    def __str__(self) -> str:
        message = self.code_to_error_message(self.code)
        if self.body is not None:
            message += f"[{self.body}]"
        return message

    @staticmethod
    def _response_to_string(obj: object) -> str:
        if type(obj) is int:
            data = _LONG_HEADER + struct.pack(">q", obj)
        elif type(obj) is float:
            data = _DOUBLE_HEADER + struct.pack(">d", obj)
        else:
            raise TypeError("Only Java Long and Double numeric bodies are supported")
        return base64.b64encode(data).decode("ascii")

    @staticmethod
    def _response_from_string(string: str) -> int | float:
        data = base64.b64decode(string, validate=True)
        for header, fmt in ((_LONG_HEADER, ">q"), (_DOUBLE_HEADER, ">d")):
            if data.startswith(header) and len(data) == len(header) + 8:
                return struct.unpack(fmt, data[len(header) :])[0]
        raise ValueError("Unsupported Java numeric payload")


OperationResponse.ACCOUNT_MANAGER_RESPONSE = OperationResponse(
    OperationResponse.ALREADY_LOGGED
)
OperationResponse.NO_USER_INCORRECT_PASSWORD_RESPONSE = OperationResponse(
    OperationResponse.NO_USER_INCORRECT_PASSWORD
)
OperationResponse.UNDEFINED_ERROR_RESPONSE = OperationResponse(
    OperationResponse.UNDEFINED_ERROR
)
OperationResponse.NOT_LOGGED_RESPONSE = OperationResponse(OperationResponse.NOT_LOGGED)
OperationResponse.INCORRECT_SESSION_RESPONSE = OperationResponse(
    OperationResponse.INCORRECT_SESSION
)
OperationResponse.SUCCEED_RESPONSE = OperationResponse(OperationResponse.SUCCEED)
OperationResponse.NO_MONEY_RESPONSE = OperationResponse(OperationResponse.NO_MONEY)
OperationResponse.ENCODING_ERROR_RESPONSE = OperationResponse(
    OperationResponse.ENCODING_ERROR
)
OperationResponse.ALREADY_INITIATED_RESPONSE = OperationResponse(
    OperationResponse.ALREADY_INITIATED
)
OperationResponse.NULL_ARGUMENT_EXCEPTION = OperationResponse(
    OperationResponse.NULL_ARGUMENT
)
OperationResponse.CONNECTION_ERROR_RESPONSE = OperationResponse(
    OperationResponse.CONNECTION_ERROR
)
