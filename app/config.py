import os


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///interview_app.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {"timeout": 30}}
    APP_TIMEZONE = "Asia/Kolkata"
    MAX_CONTENT_LENGTH = 200 * 1024 * 1024
    MAX_FORM_MEMORY_SIZE = 200 * 1024 * 1024
    LLM_BACKEND = os.getenv("LLM_BACKEND", "heuristic")
    OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b-instruct")
    LLM_TIMEOUT_SECONDS = int(os.getenv("LLM_TIMEOUT_SECONDS", "45"))
    LLAMA_CPP_MODEL_PATH = os.getenv("LLAMA_CPP_MODEL_PATH", "")
    LLAMA_CPP_N_CTX = int(os.getenv("LLAMA_CPP_N_CTX", "2048"))
    LLAMA_CPP_N_THREADS = int(os.getenv("LLAMA_CPP_N_THREADS", "4"))
