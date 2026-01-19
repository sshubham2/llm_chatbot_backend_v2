"""Token counting for different model providers."""
import tiktoken
from typing import List, Dict
from config.settings import get_settings
import logging

logger = logging.getLogger(__name__)


class TokenCounter:
    """Count tokens for different LLM providers."""

    def __init__(self):
        self.settings = get_settings()
        self._encoders: Dict[str, tiktoken.Encoding] = {}

    def _get_encoder(self, model: str) -> tiktoken.Encoding:
        """Get or create tokenizer encoder."""
        if model not in self._encoders:
            try:
                # Try to get model-specific encoder
                self._encoders[model] = tiktoken.encoding_for_model(model)
            except KeyError:
                # Fallback to cl100k_base (GPT-4, GPT-3.5)
                logger.warning(f"No specific encoder for {model}, using cl100k_base")
                self._encoders[model] = tiktoken.get_encoding("cl100k_base")
        return self._encoders[model]

    def count_tokens(self, text: str, model: str = "gpt-4") -> int:
        """
        Count tokens in text.

        Args:
            text: The text to count tokens for
            model: The model name (used to determine tokenizer)

        Returns:
            Number of tokens
        """
        if not text:
            return 0

        try:
            encoder = self._get_encoder(model)
            return len(encoder.encode(text))
        except Exception as e:
            logger.error(f"Error counting tokens: {e}")
            # Fallback: rough estimate (1 token ≈ 4 characters)
            return len(text) // 4

    def count_messages_tokens(
        self,
        messages: List[Dict[str, str]],
        model: str = "gpt-4"
    ) -> int:
        """
        Count tokens in a list of messages.

        This approximates the token count for the chat completion format.
        Different models have slightly different formats, but this is close enough.

        Args:
            messages: List of message dictionaries with 'role' and 'content'
            model: The model name

        Returns:
            Approximate number of tokens
        """
        if not messages:
            return 0

        try:
            encoder = self._get_encoder(model)
            total_tokens = 0

            for message in messages:
                # Message formatting overhead (varies by model)
                # For most models: <|start|>role\ncontrol\n<|end|>
                total_tokens += 4  # Per message overhead

                # Count role
                if "role" in message:
                    total_tokens += len(encoder.encode(message["role"]))

                # Count content
                if "content" in message:
                    total_tokens += len(encoder.encode(message["content"]))

                # Count name if present
                if "name" in message:
                    total_tokens += len(encoder.encode(message["name"]))

                # Count tool calls if present
                if "tool_calls" in message and message["tool_calls"]:
                    # Tool calls are JSON, so encode them
                    tool_calls_str = str(message["tool_calls"])
                    total_tokens += len(encoder.encode(tool_calls_str))

            # Add overhead for priming the assistant response
            total_tokens += 3

            return total_tokens

        except Exception as e:
            logger.error(f"Error counting message tokens: {e}")
            # Fallback: sum all text and rough estimate
            total_text = ""
            for message in messages:
                total_text += message.get("role", "")
                total_text += message.get("content", "")
            return len(total_text) // 4

    def estimate_cost(
        self,
        input_tokens: int,
        output_tokens: int,
        provider: str,
        model: str
    ) -> float:
        """
        Estimate cost based on token usage.

        Args:
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens
            provider: Provider name (openai, anthropic, google, ollama)
            model: Model name

        Returns:
            Estimated cost in USD
        """
        provider_config = self.settings.llm_providers.get(provider)
        if not provider_config:
            logger.warning(f"Unknown provider: {provider}")
            return 0.0

        # Find the model config
        for model_config in provider_config.models:
            if model_config.name == model:
                # Calculate cost
                input_cost = (input_tokens / 1_000_000) * model_config.cost_per_1m_input
                output_cost = (output_tokens / 1_000_000) * model_config.cost_per_1m_output
                return round(input_cost + output_cost, 6)

        logger.warning(f"Unknown model: {model} for provider: {provider}")
        return 0.0
