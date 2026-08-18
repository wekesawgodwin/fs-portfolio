from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ML Engineer Portfolio API"
    environment: str = "development"
    database_url: str = "postgresql+asyncpg://portfolio:portfolio@db:5432/portfolio"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    admin_email: str = "admin@example.com"
    admin_password: str = "change-this-admin-password"
    jwt_secret: str = "replace-this-with-a-long-random-secret"
    jwt_expire_minutes: int = 720
    upload_dir: str = "./uploads"
    public_base_url: str = "http://localhost:8000"

    ml_checkpoint_dir: str = "app/ml/checkpoints"
    chroma_persist_dir: str = "app/ml/checkpoints/rag/chroma"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    rag_collection_name: str = "healthcare_docs"
    rag_generator_dir: str = "app/ml/checkpoints/rag/generator"
    rag_top_k: int = 3

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def async_database_url(self) -> str:
        """Accept Railway's standard Postgres URL as well as an asyncpg URL."""
        value = self.database_url
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+asyncpg://", 1)
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+asyncpg://", 1)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
