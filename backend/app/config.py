from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Prismberry Claims"
    secret_key: str = "change-me-in-production-use-a-long-random-string"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480
    database_url: str = "postgresql+psycopg://prismberry:prismberry@localhost:5432/prismberry"
    upload_dir: str = "./uploads"
    max_upload_bytes: int = 5 * 1024 * 1024
    allowed_image_types: str = "image/jpeg,image/png,image/webp"
    confidence_threshold: float = 0.75
    llm_api_key: str = ""
    llm_api_url: str = "https://api.openai.com/v1/chat/completions"
    llm_model: str = "gpt-4o-mini"
    vision_api_key: str = ""
    vision_api_url: str = "https://api.openai.com/v1/chat/completions"
    vision_model: str = "gpt-4o-mini"
    cors_origins: str = "http://localhost:5173,http://localhost:8080"


settings = Settings()
