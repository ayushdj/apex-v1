"""Why a request was refused. The message is written for the person using the app."""


class Refused(Exception):
    """Any of the reasons below."""


class NotAllowed(Refused):
    """The request breaks one of the app's rules, or asks for something that isn't
    there."""


class SignInNeeded(Refused):
    def __init__(self) -> None:
        super().__init__("Please sign in.")


class SignInFailed(Refused):
    """Google didn't confirm who this is."""


class ConsentNeeded(Refused):
    """The person hasn't allowed AI coaching."""


class StillAnswering(Refused):
    """The coach is busy with this person's last message."""


class TooManyMessages(Refused):
    """The person has used up their messages for now."""


class Unavailable(Refused):
    """Something the server depends on can't be used right now."""
