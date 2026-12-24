from pydantic import BaseModel, Field

class PublishRequest(BaseModel):
    title: str = ""
    caption: str = ""
    platforms: list[str] = Field(min_length=1)
    post_type: dict[str, str] = {}
    media: list[str] = []

class RetryRequest(BaseModel):
    platforms: list[str] | None = None
