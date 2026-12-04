from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações da aplicação lidas de variáveis de ambiente (nunca do código)."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PPLANEJADOS_", extra="ignore")

    env: str = "development"
    database_url: str = "postgresql+psycopg://pplanejados:pplanejados@localhost:5432/pplanejados"
    cors_origins: list[str] = ["http://localhost:5173"]


settings = Settings()
