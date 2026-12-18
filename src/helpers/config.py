from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):

    APPLICATION_NAME: str
    APPLICATION_VERSION: str
    OPENAI_API_KEY: str
    MAINTAINER: str
    FILE_ALLOWED_EXTENSIONS_TYPES: List[str]
    FILE_MAX_SIZE_MB: int
    FILE_DEFAULT_CHUNK_SIZE: int
    
    MONGODB_URL:str
    MONGODB_DATABASE:str

    #--------------Alternative of Nested Class------------------#
    model_config =  SettingsConfigDict(
        env_file = ".env.dev",
        env_file_encoding = "utf-8",
    )
    # class Config:
    #     env_file = ".env.dev"
    #     env_file_encoding = "utf-8"
    #     case_sensitive = True
    
def get_settings()-> Settings:
    return Settings()