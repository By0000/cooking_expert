import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class Config:
    """Configuration class for the application"""

    # Flask configuration
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key')
    DEBUG = os.getenv('FLASK_DEBUG', 'True').lower() == 'true'

    # Host and port configuration
    HOST = os.getenv('HOST', '0.0.0.0')
    PORT = int(os.getenv('PORT', 5002))

    # OpenAI configuration
    OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
    OPENAI_MODEL = os.getenv('OPENAI_MODEL', 'gpt-3.5-turbo')
    OPENAI_TEMPERATURE = float(os.getenv('OPENAI_TEMPERATURE', 0.1))
    OPENAI_MAX_TOKENS = int(os.getenv('OPENAI_MAX_TOKENS', 2000))
    OPENAI_ORGANIZATION = os.getenv('OPENAI_ORGANIZATION')
    OPENAI_BASE_URL = os.getenv('OPENAI_BASE_URL')  # 支持自定义API端点

    # LLM extraction configuration
    ENABLE_LLM_EXTRACTION = os.getenv('ENABLE_LLM_EXTRACTION', 'True').lower() == 'true'
    FALLBACK_ON_ERROR = os.getenv('FALLBACK_ON_ERROR', 'True').lower() == 'true'
    ENABLE_VALIDATION = os.getenv('ENABLE_VALIDATION', 'True').lower() == 'true'

    # Prompt management configuration
    PROMPTS_FILE = os.getenv('PROMPTS_FILE', 'prompts.json')
    PROMPT_TEMPLATES_DIR = os.getenv('PROMPT_TEMPLATES_DIR', 'prompt_templates')
    ENABLE_CUSTOM_PROMPTS = os.getenv('ENABLE_CUSTOM_PROMPTS', 'True').lower() == 'true'

    # LLM provider configuration
    LLM_PROVIDER = os.getenv('LLM_PROVIDER', 'openai')  # openai, azure_openai, anthropic, local
    AZURE_OPENAI_ENDPOINT = os.getenv('AZURE_OPENAI_ENDPOINT')
    AZURE_OPENAI_API_VERSION = os.getenv('AZURE_OPENAI_API_VERSION', '2023-12-01-preview')
    ANTHROPIC_API_KEY = os.getenv('ANTHROPIC_API_KEY')

    # Retry configuration
    MAX_RETRIES = int(os.getenv('MAX_RETRIES', 3))
    RETRY_WAIT_MIN = float(os.getenv('RETRY_WAIT_MIN', 4))
    RETRY_WAIT_MAX = float(os.getenv('RETRY_WAIT_MAX', 10))

    # Performance configuration
    BATCH_SIZE = int(os.getenv('BATCH_SIZE', 5))
    REQUEST_TIMEOUT = int(os.getenv('REQUEST_TIMEOUT', 60))
    RATE_LIMIT_DELAY = float(os.getenv('RATE_LIMIT_DELAY', 1.0))

    # Cost control configuration
    DAILY_TOKEN_LIMIT = int(os.getenv('DAILY_TOKEN_LIMIT', 100000))
    COST_ALERT_THRESHOLD = float(os.getenv('COST_ALERT_THRESHOLD', 10.0))
    ENABLE_COST_TRACKING = os.getenv('ENABLE_COST_TRACKING', 'True').lower() == 'true'

    # Logging configuration
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FILE = os.getenv('LOG_FILE', 'app.log')
    ENABLE_REQUEST_LOGGING = os.getenv('ENABLE_REQUEST_LOGGING', 'False').lower() == 'true'

    # Cache configuration
    ENABLE_CACHE = os.getenv('ENABLE_CACHE', 'True').lower() == 'true'
    CACHE_TTL = int(os.getenv('CACHE_TTL', 3600))  # 1 hour
    CACHE_SIZE = int(os.getenv('CACHE_SIZE', 1000))

    # Feature flags
    
    @classmethod
    def validate_config(cls):
        """Validate configuration settings"""
        errors = []
        warnings = []

        # LLM configuration validation
        if cls.ENABLE_LLM_EXTRACTION:
            if cls.LLM_PROVIDER == 'openai':
                if not cls.OPENAI_API_KEY and not cls.OPENAI_BASE_URL:
                    errors.append("OPENAI_API_KEY is required when using official OpenAI endpoint")
                elif not cls.OPENAI_API_KEY and cls.OPENAI_BASE_URL:
                    warnings.append("Using custom endpoint without API key (may work for local models)")
            elif cls.LLM_PROVIDER == 'azure_openai' and not cls.AZURE_OPENAI_ENDPOINT:
                errors.append("AZURE_OPENAI_ENDPOINT is required when Azure OpenAI is enabled")
            elif cls.LLM_PROVIDER == 'anthropic' and not cls.ANTHROPIC_API_KEY:
                errors.append("ANTHROPIC_API_KEY is required when Anthropic LLM is enabled")

        # Port validation
        if cls.PORT < 1 or cls.PORT > 65535:
            errors.append("PORT must be between 1 and 65535")

        # LLM parameters validation
        if cls.OPENAI_TEMPERATURE < 0 or cls.OPENAI_TEMPERATURE > 2:
            errors.append("OPENAI_TEMPERATURE must be between 0 and 2")

        if cls.OPENAI_MAX_TOKENS < 1:
            errors.append("OPENAI_MAX_TOKENS must be greater than 0")

        # Performance parameters validation
        if cls.MAX_RETRIES < 1 or cls.MAX_RETRIES > 10:
            warnings.append("MAX_RETRIES should be between 1 and 10 for optimal performance")

        if cls.REQUEST_TIMEOUT < 10 or cls.REQUEST_TIMEOUT > 300:
            warnings.append("REQUEST_TIMEOUT should be between 10 and 300 seconds")

        # Cost control validation
        if cls.DAILY_TOKEN_LIMIT < 1000:
            warnings.append("DAILY_TOKEN_LIMIT is very low, may affect usage")

        if cls.COST_ALERT_THRESHOLD < 1:
            warnings.append("COST_ALERT_THRESHOLD is very low, may cause frequent alerts")

        # File path validation
        if cls.PROMPTS_FILE and not cls.PROMPTS_FILE.endswith('.json'):
            warnings.append("PROMPTS_FILE should have .json extension")

        return errors, warnings

    @classmethod
    def get_llm_config(cls) -> dict:
        """Get LLM-specific configuration"""
        return {
            "provider": cls.LLM_PROVIDER,
            "model": cls.OPENAI_MODEL,
            "temperature": cls.OPENAI_TEMPERATURE,
            "max_tokens": cls.OPENAI_MAX_TOKENS,
            "organization": cls.OPENAI_ORGANIZATION,
            "api_key": cls.OPENAI_API_KEY,
            "base_url": cls.OPENAI_BASE_URL,
            "azure_endpoint": cls.AZURE_OPENAI_ENDPOINT,
            "azure_api_version": cls.AZURE_OPENAI_API_VERSION,
            "anthropic_key": cls.ANTHROPIC_API_KEY
        }

    @classmethod
    def get_feature_flags(cls) -> dict:
        """Get feature flag configuration"""
        return {
            "llm_extraction": cls.ENABLE_LLM_EXTRACTION,
            "validation": cls.ENABLE_VALIDATION,
            "custom_prompts": cls.ENABLE_CUSTOM_PROMPTS,
            "cost_tracking": cls.ENABLE_COST_TRACKING,
            "cache": cls.ENABLE_CACHE,
            "request_logging": cls.ENABLE_REQUEST_LOGGING
        }

    @classmethod
    def get_performance_config(cls) -> dict:
        """Get performance-related configuration"""
        return {
            "batch_size": cls.BATCH_SIZE,
            "request_timeout": cls.REQUEST_TIMEOUT,
            "rate_limit_delay": cls.RATE_LIMIT_DELAY,
            "max_retries": cls.MAX_RETRIES,
            "retry_wait_min": cls.RETRY_WAIT_MIN,
            "retry_wait_max": cls.RETRY_WAIT_MAX,
            "cache_ttl": cls.CACHE_TTL,
            "cache_size": cls.CACHE_SIZE
        }