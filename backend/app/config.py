from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"

    upload_dir: str = "uploads"
    max_result_rows: int = 200
    max_tool_iterations: int = 8
    python_exec_timeout_seconds: int = 10

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


settings = Settings()
