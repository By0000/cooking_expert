class CookingError(Exception):
    """Base error for actionable V2 failures."""


class ConfigurationError(CookingError):
    """Configuration is missing or invalid."""


class MissingSecretError(ConfigurationError):
    """One or more required secret fields are absent."""


class MissingEffectiveFingerprint(CookingError):
    """A derived asset cannot be keyed without its required fingerprint."""


class RevisionConflict(CookingError):
    """An immutable revision was attempted with different content."""
