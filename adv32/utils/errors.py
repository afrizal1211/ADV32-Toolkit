"""Exception hierarchy for the toolkit."""


class Adv32Error(Exception):
    """Base class for every toolkit error."""


class FormatError(Adv32Error):
    """A file does not match the structure the parser expects."""


class TruncatedFileError(FormatError):
    """The file ends in the middle of a structure."""


class EncodingError(Adv32Error):
    """Text cannot be represented in the target character encoding."""


class UnencodableCharacterError(EncodingError):
    """One or more characters have no CP932 representation."""

    def __init__(self, message: str, *, snippet: str = "", characters: str = "") -> None:
        super().__init__(message)
        self.snippet = snippet
        self.characters = characters


class ProfileError(Adv32Error):
    """A profile is missing, malformed, or references unknown rules."""


class RebuildError(Adv32Error):
    """A rebuild would change structure in a way the profile forbids."""


class SourceGuardError(Adv32Error):
    """Translation source text no longer matches the binary."""
