import secrets

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações da aplicação lidas de variáveis de ambiente (nunca do código)."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PPLANEJADOS_", extra="ignore")

    env: str = "development"
    database_url: str = "postgresql+psycopg://pplanejados:pplanejados@localhost:5432/pplanejados"
    cors_origins: list[str] = ["http://localhost:5173"]

    jwt_secret: SecretStr | None = None
    acesso_minutos: int = 15
    refresh_dias: int = 7
    cookie_path: str = "/api/auth"

    arquivos_dir: str = "arquivos"
    app_url: str = "http://localhost:5173"

    login_max_tentativas: int = 5
    login_bloqueio_minutos: int = 15

    ia_chave: SecretStr | None = None
    ia_chave_arquivo: str | None = None
    ia_modelo: str = "claude-sonnet-5-5"
    ia_limite_dia: int = 30
    ia_timeout: int = 300
    ia_modelo_conceito: str = "claude-opus-5-5"
    ia_modelo_critica: str = "claude-opus-5-5"

    cifra_chave: SecretStr | None = None
    cifra_chave_arquivo: str | None = None

    @model_validator(mode="after")
    def _exigir_segredo_fora_do_dev(self) -> "Settings":
        """Exige segredo forte e endereço https do app fora do dev; no dev gera o segredo."""
        if self.jwt_secret is None:
            if self.env in ("production", "staging"):
                raise ValueError("PPLANEJADOS_JWT_SECRET é obrigatório fora do desenvolvimento")
            self.jwt_secret = SecretStr(secrets.token_urlsafe(48))
        if len(self.jwt_secret.get_secret_value()) < 32:
            raise ValueError("PPLANEJADOS_JWT_SECRET precisa ter pelo menos 32 caracteres")
        if self.env in ("production", "staging") and not self.app_url.startswith("https://"):
            raise ValueError("PPLANEJADOS_APP_URL precisa ser o endereço https do app")
        return self

    @property
    def cookie_seguro(self) -> bool:
        """Diz se o cookie de sessão exige HTTPS (sempre, menos no desenvolvimento local)."""
        return self.env not in ("development", "test")


settings = Settings()
