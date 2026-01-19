"""Load and validate all configuration from YAML + env files."""
from pathlib import Path
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
import yaml
import os
import re
from typing import Optional, Dict, List, Any

CONFIG_DIR = Path(__file__).parent


class LLMModelConfig(BaseModel):
    """Configuration for a specific LLM model."""
    name: str
    context_limit: int
    cost_per_1m_input: float = 0.0
    cost_per_1m_output: float = 0.0


class LLMProviderConfig(BaseModel):
    """Configuration for an LLM provider."""
    default_model: str
    models: List[LLMModelConfig]
    base_url: Optional[str] = None


class ContextConfig(BaseModel):
    """Context management configuration."""
    default_max_tokens: int
    compression: Dict[str, Any]
    summarization: Dict[str, Any]


class ChatConfig(BaseModel):
    """Chat service configuration."""
    max_concurrent_sessions: int
    session_timeout_minutes: int
    enable_session_persistence: bool
    enable_streaming: bool
    stream_chunk_size: int


class AgentConfig(BaseModel):
    """Agent configuration."""
    default_system_prompt: str
    max_iterations: int
    enable_verbose_logging: bool
    max_tool_calls_per_turn: int
    tool_call_timeout_seconds: int


def _substitute_env_vars(config_dict: Any) -> Any:
    """Recursively substitute ${VAR_NAME} with environment variables."""
    if isinstance(config_dict, dict):
        return {k: _substitute_env_vars(v) for k, v in config_dict.items()}
    elif isinstance(config_dict, list):
        return [_substitute_env_vars(item) for item in config_dict]
    elif isinstance(config_dict, str):
        # Replace ${VAR_NAME} with env var value
        pattern = r'\$\{([A-Z_][A-Z0-9_]*)\}'

        def replacer(match: re.Match) -> str:
            var_name = match.group(1)
            return os.getenv(var_name, match.group(0))

        return re.sub(pattern, replacer, config_dict)
    return config_dict


class Settings(BaseSettings):
    """Application settings loaded from YAML + env."""
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False  # Allow LLM_PROVIDER to match llm_provider
    )

    # API Keys (from .env)
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    google_api_key: Optional[str] = None
    tavily_api_key: Optional[str] = None
    ollama_base_url: str = "http://localhost:11434"

    # Loaded from YAML
    llm_providers: Dict[str, LLMProviderConfig] = {}
    llm_defaults: Dict[str, Any] = {}
    context_config: Optional[ContextConfig] = None
    chat_config: Optional[ChatConfig] = None
    agent_config: Optional[AgentConfig] = None
    system_prompts: Dict[str, Dict[str, str]] = {}
    mcp_servers: List[Dict[str, Any]] = []

    # Overrides (from env)
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    llm_temperature: float = 0.7

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    log_level: str = "INFO"

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/sessions.db"

    # Runtime-loaded YAML configs (set in __init__)
    llm_providers: Dict[str, LLMProviderConfig] = {}
    llm_defaults: Dict[str, Any] = {}
    context_config: Optional[ContextConfig] = None
    chat_config: Optional[ChatConfig] = None
    agent_config: Optional[AgentConfig] = None
    system_prompts: Dict[str, Any] = {}
    mcp_servers: List[Dict[str, Any]] = []
    rate_limits: Dict[str, Any] = {}

    def __init__(self, **kwargs: Any):
        super().__init__(**kwargs)
        # Export API keys to os.environ so they can be used in YAML substitution
        self._export_to_environ()
        self._load_yaml_configs()

    def _export_to_environ(self) -> None:
        """
        Export all settings to os.environ for YAML ${VAR} substitution.

        This allows any variable from .env to be used in YAML files with ${VAR_NAME} syntax.
        """
        # Get all fields from the Settings model
        for field_name, field_value in self.model_dump().items():
            if field_value is not None:
                # Convert field name to uppercase env var format
                env_var_name = field_name.upper()

                # Only export string values (API keys, URLs, etc.)
                if isinstance(field_value, str):
                    os.environ[env_var_name] = field_value

        # Also directly load any additional env vars from .env file that aren't in the model
        # This handles cases like TAVILY_API_KEY, FIREWORKS_API_KEY, etc. that may not be defined as fields
        from dotenv import load_dotenv
        load_dotenv(override=False)  # Don't override what we just set

    def _load_yaml_configs(self) -> None:
        """Load all YAML configuration files."""
        # Load LLM config
        with open(CONFIG_DIR / "llm_config.yaml") as f:
            llm_config = yaml.safe_load(f)
            llm_config = _substitute_env_vars(llm_config)
            self.llm_providers = {
                name: LLMProviderConfig(**config)
                for name, config in llm_config["providers"].items()
            }
            self.llm_defaults = llm_config["defaults"]

        # Load chat config
        with open(CONFIG_DIR / "chat_config.yaml") as f:
            config = yaml.safe_load(f)
            config = _substitute_env_vars(config)
            self.context_config = ContextConfig(**config["context"])
            self.chat_config = ChatConfig(**config["chat"])
            self.agent_config = AgentConfig(**config["agent"])

        # Load system prompts
        with open(CONFIG_DIR / "system_prompts.yaml") as f:
            prompts = yaml.safe_load(f)
            prompts = _substitute_env_vars(prompts)
            self.system_prompts = prompts["prompts"]

        # Load MCP servers
        with open(CONFIG_DIR / "mcp_servers.yaml") as f:
            servers = yaml.safe_load(f)
            servers = _substitute_env_vars(servers)
            self.mcp_servers = servers.get("servers", [])
            # Debug: Log the first server endpoint to verify substitution
            if self.mcp_servers:
                import logging
                logger = logging.getLogger(__name__)
                logger.info(f"MCP Server endpoints after substitution: {[s.get('endpoint') for s in self.mcp_servers[:2]]}")

        # Load rate limits
        with open(CONFIG_DIR / "rate_limits.yaml") as f:
            rate_limits = yaml.safe_load(f)
            rate_limits = _substitute_env_vars(rate_limits)
            self.rate_limits = rate_limits

    def get_llm_provider(self) -> str:
        """Get LLM provider (env override or YAML default)."""
        return self.llm_provider or self.llm_defaults["provider"]

    def get_llm_model(self) -> str:
        """Get LLM model (env override or YAML default)."""
        return self.llm_model or self.llm_defaults["model"]

    def get_model_context_limit(self, provider: str, model: str) -> int:
        """Get context limit for a specific model."""
        provider_config = self.llm_providers.get(provider)
        if not provider_config:
            return self.context_config.default_max_tokens if self.context_config else 100000

        for model_config in provider_config.models:
            if model_config.name == model:
                return model_config.context_limit

        return self.context_config.default_max_tokens if self.context_config else 100000

    def get_system_prompt(self, prompt_name: Optional[str] = None) -> str:
        """Get system prompt by name."""
        if not self.agent_config:
            return ""

        name = prompt_name or self.agent_config.default_system_prompt
        prompt = self.system_prompts.get(name)
        if not prompt:
            prompt = self.system_prompts.get("default", {})
        return prompt.get("content", "")


# Singleton instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create settings singleton."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
