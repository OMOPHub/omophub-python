"""Validate SDK inputs before Python can coerce them by truthiness."""


def require_flags(**flags: bool) -> None:
    for name, value in flags.items():
        if not isinstance(value, bool):
            raise TypeError(f"{name} must be a boolean")
