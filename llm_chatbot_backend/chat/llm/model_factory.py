"""LLM model factory using unified init_chat_model."""
import logging
import os
from typing import Optional
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from config.settings import get_settings
from llm_chatbot_backend.core.exceptions.exceptions import ModelNotFoundError

logger = logging.getLogger(__name__)


class ModelFactory:
    """Factory for creating LLM instances using unified init_chat_model."""

    def __init__(self):
        self.settings = get_settings()
        self._current_provider: Optional[str] = None
        self._current_model: Optional[str] = None
        self._current_temperature: Optional[str] = None

    def create_llm(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        **kwargs
    ) -> BaseChatModel:
        """
        Create an LLM instance using init_chat_model.

        This method uses LangChain's unified init_chat_model which automatically
        selects the correct provider class based on the model name and provider.

        Args:
            provider: LLM provider (openai, anthropic, google, ollama)
            model: Model name (e.g., "gpt-4o", "claude-sonnet-4")
            temperature: Sampling temperature (0.0-1.0)
            **kwargs: Additional provider-specific parameters

        Returns:
            BaseChatModel instance ready to use

        Raises:
            ModelNotFoundError: If provider or model not found in config
            ValueError: If API key missing for paid providers
        """
        # Use config defaults if not provided
        if provider is None:
            provider = self.settings.get_llm_provider()
        if model is None:
            model = self.settings.get_llm_model()
        if temperature is None:
            temperature = self.settings.llm_temperature

        # Store current configuration
        self._current_provider = provider
        self._current_model = model

        logger.debug(f"Creating LLM with provider={provider}, model={model}, temperature={temperature}")

        # Validate provider exists in config
        provider_config = self.settings.llm_providers.get(provider)
        if not provider_config:
            raise ModelNotFoundError(f"Provider '{provider}' not found in configuration")

        # Validate model exists for provider
        model_config = None
        logger.debug(f"Available models for {provider}: {[m.name for m in provider_config.models]}")
        for m in provider_config.models:
            logger.debug(f"Comparing '{m.name}' == '{model}': {m.name == model}")
            if m.name == model:
                model_config = m
                break

        if not model_config:
            raise ModelNotFoundError(
                f"Model '{model}' not found for provider '{provider}'. Available: {[m.name for m in provider_config.models]}"
            )

        # Check API key for non-local providers
        api_key_required = provider in ["openai", "anthropic", "google"]
        if api_key_required:
            # Get API key from settings (which loads from .env)
            api_key = None
            if provider == "openai":
                api_key = self.settings.openai_api_key
            elif provider == "anthropic":
                api_key = self.settings.anthropic_api_key
            elif provider == "google":
                api_key = self.settings.google_api_key

            if not api_key:
                api_key_env = f"{provider.upper()}_API_KEY"
                logger.warning(
                    f"API key not found for {provider}. "
                    f"Set {api_key_env} in .env file."
                )
                raise ValueError(f"Missing API key: {api_key_env}")

            # Set API key in environment so init_chat_model can find it
            api_key_env = f"{provider.upper()}_API_KEY"
            os.environ[api_key_env] = api_key

        # Build init_chat_model kwargs
        init_kwargs = {
            "model": model,
            "model_provider": provider,
            "temperature": temperature,
        }

        # Add provider-specific configurations
        if provider == "ollama":
            # Ollama specific: base_url
            base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
            init_kwargs["base_url"] = base_url

        # Merge any additional kwargs
        init_kwargs.update(kwargs)

        try:
            # Use init_chat_model - this is the REQUIRED approach
            llm = init_chat_model(**init_kwargs)

            logger.info(
                f"Created LLM: provider={provider}, model={model}, "
                f"temperature={temperature}, context_limit={model_config.context_limit}"
            )

            return llm

        except Exception as e:
            logger.error(f"Failed to create LLM: {e}")
            raise ModelNotFoundError(
                f"Failed to initialize model '{model}' for provider '{provider}': {e}"
            )

    def get_current_config(self) -> dict:
        """Get current provider and model configuration."""
        return {
            "provider": self._current_provider or self.settings.get_llm_provider(),
            "model": self._current_model or self.settings.get_llm_model(),
            "temperature": self._current_temperature or self.settings.llm_temperature,
        }

    def switch_model(
        self,
        provider: str,
        model: str,
        temperature: Optional[float] = None
    ) -> BaseChatModel:
        """
        Switch to a different provider/model at runtime.

        This enables dynamic model switching without restarting the application.

        Args:
            provider: New provider name
            model: New model name
            temperature: Optional new temperature

        Returns:
            New LLM instance

        Raises:
            ModelNotFoundError: If provider or model not found
        """
        logger.info(f"Switching model: {provider}/{model}")
        return self.create_llm(provider=provider, model=model, temperature=temperature)


# Singleton instance
_model_factory: Optional[ModelFactory] = None


def get_model_factory() -> ModelFactory:
    """Get or create model factory singleton."""
    global _model_factory
    if _model_factory is None:
        _model_factory = ModelFactory()
    return _model_factory
