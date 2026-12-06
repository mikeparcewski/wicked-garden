from dataclasses import asdict, dataclass


@dataclass
class Hub:
    status: str


def read_asdict(obj):
    return asdict(obj)["status"]


def read_dict(obj):
    return obj.__dict__["status"]


def read_getattr(obj):
    return getattr(obj, "status")


def read_hasattr(obj):
    return hasattr(obj, "status")


def read_asdict_multiline(obj):
    return asdict(
        obj
    )[
        "status"
    ]


def read_dict_multiline(obj):
    return obj.__dict__[
        "status"
    ]


def read_getattr_multiline(obj):
    return getattr(
        obj,
        "status"
    )


def read_hasattr_multiline(obj):
    return hasattr(
        obj,
        "status"
    )
