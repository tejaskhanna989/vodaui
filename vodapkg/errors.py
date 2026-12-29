"""Typed errors with actionable messages for VodaPKG."""


class VonePkgError(Exception):
    """Base error for all VodaPKG failures."""

    exit_code = 1

    def __init__(self, message: str, hint: str | None = None):
        super().__init__(message)
        self.message = message
        self.hint = hint

    def format(self) -> str:
        text = f"error: {self.message}"
        if self.hint:
            text += f"\nhint: {self.hint}"
        return text


class ManifestError(VonePkgError):
    """Invalid or missing vodapkg.toml / manifest.json."""


class ValidationError(VonePkgError):
    """Package or device-side validation failed."""

    exit_code = 2


class BuildError(VonePkgError):
    """Compilation or payload preparation failed."""

    exit_code = 3


class PackageError(VonePkgError):
    """Package creation, reading or integrity verification failed."""

    exit_code = 4


class SignatureError(VonePkgError):
    """Signature missing, malformed or invalid."""

    exit_code = 5


class DeviceError(VonePkgError):
    """Device detection, transfer or installation service failure."""

    exit_code = 6


class ServiceError(VonePkgError):
    """Device-side installation service error."""

    exit_code = 7
