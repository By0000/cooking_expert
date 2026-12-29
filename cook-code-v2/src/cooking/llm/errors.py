class LLMError(RuntimeError):
    """Base error raised by the LLM gateway."""


class LLMConfigurationError(LLMError):
    pass


class LLMProviderError(LLMError):
    pass
