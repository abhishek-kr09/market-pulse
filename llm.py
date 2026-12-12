from langchain_core.language_models import BaseChatModel

from config import get_settings


class LLMConfigurationError(RuntimeError):
    pass


def get_chat_model() -> BaseChatModel:
    settings = get_settings()
    if settings.llm_provider == "gemini":
        if not settings.gemini_api_key:
            raise LLMConfigurationError(
                "Set GEMINI_API_KEY in .env to use the configured Gemini provider."
            )
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=settings.llm_model,
            google_api_key=settings.gemini_api_key,
        )

    if settings.llm_provider == "openai":
        if not settings.openai_api_key:
            raise LLMConfigurationError(
                "Set OPENAI_API_KEY in .env to use the configured OpenAI provider."
            )
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.openai_api_key,
            temperature=0,
        )

    if not settings.anthropic_api_key:
        raise LLMConfigurationError(
            "Set ANTHROPIC_API_KEY in .env to use the configured Anthropic provider."
        )
    from langchain_anthropic import ChatAnthropic

    return ChatAnthropic(
        model=settings.llm_model,
        api_key=settings.anthropic_api_key,
        temperature=0,
    )
