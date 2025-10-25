from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='DB_', extra='ignore')

    HOST: str = Field('postgres', description="PostgreSQL host address (Docker service name)")
    PORT: int = Field(5432, description="PostgreSQL port")
    NAME: str = Field('aegissync_db', description="Database name for the application")
    USER: str = Field('aegissync_user', description="Database user name")
    PASSWORD: str = Field('supersecret', description="Database password")

    @property
    def url(self) -> str:
        return f"postgresql+asyncpg://{self.USER}:{self.PASSWORD}@{self.HOST}:{self.PORT}/{self.NAME}"


class ConsensusSettings(BaseSettings):
    model_config = SettingsConfigDict(extra='ignore')

    MINING_DIFFICULTY: int = Field(4, description="Number of leading zeros required for a new block hash (Proof of Work simulation).")
    BLOCK_SIZE_LIMIT: int = Field(10, description="Maximum number of unconfirmed votes per block.")
    SYNC_INTERVAL_SECONDS: float = Field(5.0, description="Interval at which the server attempts to create a new block.")


class AppSettings(BaseSettings):
    DB: DatabaseSettings = DatabaseSettings()
    CONSENSUS: ConsensusSettings = ConsensusSettings()


SETTINGS = AppSettings()
