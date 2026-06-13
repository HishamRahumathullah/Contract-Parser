from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str
    AI_PROVIDER: str = "groq"
    GROQ_API_KEY: str = ""
    OPENROUTER_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    OPENAI_MAX_DAILY_COST: float = 5.00
    CACHE_PATH: str = "/data/cache.db"
    QUEUE_PATH: str = "/data/queue.db"
    R2_ENDPOINT: str = ""
    R2_ACCESS_KEY_ID: str = ""
    R2_SECRET_ACCESS_KEY: str = ""
    R2_BUCKET_NAME: str = ""
    MEILI_HOST: str = "http://search:7700"
    MEILI_MASTER_KEY: str = ""
    CLERK_SECRET_KEY: str = ""
    CLERK_PUBLISHABLE_KEY: str = ""
    
    class Config:
        env_file = ".env"

settings = Settings()
