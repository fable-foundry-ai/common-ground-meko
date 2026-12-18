"""Domain errors. Every error raised by tallybook is a TallyError with a stable code."""


class TallyError(Exception):
    code = "E_TALLY"

    def __init__(self, message: str):
        super().__init__(f"{self.code}: {message}")
        self.message = message


class InvalidAmount(TallyError):
    code = "E_AMOUNT"


class UnknownMember(TallyError):
    code = "E_MEMBER"


class DuplicateMember(TallyError):
    code = "E_DUPLICATE"


class NotFound(TallyError):
    code = "E_NOT_FOUND"


class InvalidInput(TallyError):
    code = "E_INPUT"
