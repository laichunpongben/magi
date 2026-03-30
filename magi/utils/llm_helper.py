# llm_helper.py

from phi.model.openai import OpenAIChat
from phi.model.google import Gemini
from phi.embedder.openai import OpenAIEmbedder
from phi.embedder.ollama import OllamaEmbedder

from utils.logging_helper import logger
from config import OPENAI_API_KEY, OPENAI_MODEL, GOOGLE_API_KEY, LLM_PROVIDER, EMBED_PROVIDER

def get_llm_model(model_id=None, api_key=None, **kwargs):
    """
    Returns the appropriate LLM model based on the LLM_PROVIDER configuration.

    Defaults to OpenAI if LLM_PROVIDER is not set or unsupported.

    **kwargs: Additional arguments to pass to the model initialization.
    api_key: Optionally override the default API key.

    Returns:
        An instance of OpenAIChat or Gemini.

    Raises:
        ValueError: If OpenAI API key is missing when required.
    """
    provider = LLM_PROVIDER.lower() if LLM_PROVIDER else "openai"

    logger.debug(f"Selecting LLM model based on provider: {provider}")

    # Use provider-aware default model_id
    if not model_id:
        if provider == "gemini":
            model_id = "gemini-2.0-flash-exp"
        else:
            model_id = OPENAI_MODEL

    # Use the provided api_key if available, otherwise fall back to the default
    api_key = api_key or OPENAI_API_KEY or GOOGLE_API_KEY

    # kwargs that are OpenAI-specific and unsupported by Gemini
    _OPENAI_ONLY_KWARGS = {"response_format", "structured_outputs"}

    if provider == "openai":
        if not api_key:
            logger.error("API key is missing.")
            raise ValueError("API key is not set in config.py, environment variables, or provided as an argument.")
        logger.debug("Using OpenAI LLM model.")
        return OpenAIChat(id=model_id, api_key=api_key, **kwargs)

    elif provider == "gemini":
        if not GOOGLE_API_KEY:
            logger.error("GOOGLE_API_KEY is missing.")
            raise ValueError("GOOGLE_API_KEY is not set in config.py or environment variables.")

        # Filter out OpenAI-specific kwargs that Gemini does not support
        unsupported = {k: v for k, v in kwargs.items() if k in _OPENAI_ONLY_KWARGS}
        if unsupported:
            logger.warning(
                f"Gemini provider does not support kwargs: {list(unsupported.keys())}. "
                "These will be ignored."
            )
        gemini_kwargs = {k: v for k, v in kwargs.items() if k not in _OPENAI_ONLY_KWARGS}

        logger.info("Using Gemini LLM model.")
        return Gemini(id=model_id, api_key=GOOGLE_API_KEY, **gemini_kwargs)
    else:
        logger.warning(f"Unsupported LLM_PROVIDER '{LLM_PROVIDER}'. Defaulting to OpenAI.")
        if not api_key:
            logger.error("API key is missing.")
            raise ValueError("API key is not set in config.py, environment variables, or provided as an argument.")
        return OpenAIChat(id=OPENAI_MODEL, api_key=api_key, **kwargs)


def get_embedder(model_id=None, api_key=None):
    """
    Returns the appropriate embedder based on the LLM_PROVIDER configuration.

    Defaults to OpenAIEmbedder if LLM_PROVIDER is not set or unsupported.

    **kwargs: Additional arguments to pass to the embedder initialization.
    api_key: Optionally override the default API key.

    Returns:
        An instance of OpenAIEmbedder or GeminiEmbedder.

    Raises:
        ValueError: If OpenAI API key is missing when required.
    """
    provider = EMBED_PROVIDER.lower() if EMBED_PROVIDER else "nomic"

    logger.debug(f"Selecting embedder based on provider: {provider}")

    # Use the provided api_key if available, otherwise fall back to the default
    model_id = model_id or OPENAI_MODEL
    api_key = api_key or OPENAI_API_KEY

    if provider == "nomic":
        return OllamaEmbedder(model="nomic-embed-text", dimensions=768)
    elif provider == "openai":
        if not api_key:
            logger.error("API key is missing.")
            raise ValueError("API key is not set in config.py, environment variables, or provided as an argument.")
        logger.debug("Using OpenAI Embedder.")
        return OpenAIEmbedder(model="text-embedding-3-small", dimensions=512, api_key=api_key)
    else:
        logger.warning(f"Unsupported EMBED_PROVIDER '{EMBED_PROVIDER}'. Defaulting to OllamaEmbedder.")
        return OllamaEmbedder(model="nomic-embed-text", dimensions=768)