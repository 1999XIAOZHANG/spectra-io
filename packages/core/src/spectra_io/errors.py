"""Exception hierarchy."""

from __future__ import annotations


class SpectraIOError(Exception):
    """Base class for every error raised by spectra-io."""


class UnknownFormatError(SpectraIOError):
    """No registered plugin claims the file."""

    def __init__(self, message: str, *, candidates: tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.candidates = candidates


class AmbiguousFormatError(UnknownFormatError):
    """Several plugins claim a file with equally strong evidence."""

    def __init__(self, message: str, *, candidates: tuple[str, ...] = ()) -> None:
        super().__init__(message, candidates=candidates)


class KnownButRejectedError(SpectraIOError):
    """The file is a known format, but this release deliberately rejects it.

    This is distinct from :class:`UnknownFormatError`: the detector recognised
    the format from content or extension, and the reader chose not to parse it.
    ``reason`` explains why, and ``suggestion`` tells the user how to proceed.
    """

    def __init__(
        self,
        message: str,
        *,
        format_name: str | None = None,
        reason: str = "",
        suggestion: str = "",
        candidates: tuple[str, ...] = (),
    ) -> None:
        super().__init__(message)
        self.format_name = format_name
        self.reason = reason
        self.suggestion = suggestion
        self.candidates = candidates


class FormatError(SpectraIOError):
    """The file is not the format it claims to be, or is malformed."""

    def __init__(
        self,
        message: str,
        *,
        offset: int | None = None,
        format_name: str | None = None,
    ) -> None:
        super().__init__(message)
        self.offset = offset
        self.format_name = format_name


class WriteNotSupportedError(SpectraIOError):
    """The plugin can read this format but not write it."""


class MissingDependencyError(SpectraIOError):
    """An optional dependency is needed to read or write this format."""

    def __init__(self, message: str, *, package: str | None = None) -> None:
        super().__init__(message)
        self.package = package


class MissingExtraError(MissingDependencyError):
    """A plugin needs an optional extra that is not installed.

    The default installation only requires numpy, so a plugin that reads a
    container format (HDF5, Parquet, ...) ships the third party library as an
    extra. The error names both the missing package and the extra to install.
    """

    def __init__(
        self,
        message: str,
        *,
        package: str | None = None,
        extra: str | None = None,
    ) -> None:
        super().__init__(message, package=package)
        self.extra = extra


class PluginError(SpectraIOError):
    """A plugin could not be loaded or is incompatible with the core."""
