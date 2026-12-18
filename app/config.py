import os


class Settings:
    """Configuración leída de variables de entorno (con valores por defecto para desarrollo)."""

    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./voting.db")

    # Autenticación JWT (extra opcional). Si AUTH_ENABLED=false los endpoints son públicos.
    AUTH_ENABLED: bool = os.getenv("AUTH_ENABLED", "false").lower() == "true"
    JWT_SECRET: str = os.getenv("JWT_SECRET", "cambia-este-secreto-en-produccion")
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
    ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "admin123")


settings = Settings()
