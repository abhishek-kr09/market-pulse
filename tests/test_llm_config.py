from langchain_core.exceptions import LangChainException

from config import DEFAULT_MODELS, get_settings
from nodes.planning import plan_search_node


def test_gemini_default_model_uses_current_supported_model(monkeypatch) -> None:
    monkeypatch.setattr("config.load_dotenv", lambda: None)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.delenv("LLM_MODEL", raising=False)

    assert get_settings().llm_model == DEFAULT_MODELS["gemini"]
    assert DEFAULT_MODELS["gemini"] == "gemini-3.5-flash-lite"


def test_provider_failure_returns_graph_error_instead_of_raising(monkeypatch) -> None:
    class FailedStructuredModel:
        def invoke(self, _messages):
            raise LangChainException("model not found")

    class FailedChatModel:
        def with_structured_output(self, _schema):
            return FailedStructuredModel()

    monkeypatch.setattr(
        "nodes.planning.get_chat_model", lambda: FailedChatModel()
    )
    result = plan_search_node(
        {
            "validated_request": {
                "job_role": "Data Analyst",
                "location": "Bengaluru",
                "experience_level": "mid-level",
                "work_mode": "hybrid",
                "currency": "INR",
            }
        }
    )

    assert result["status"] == "error"
    assert "model not found" in result["validation_errors"][0]
