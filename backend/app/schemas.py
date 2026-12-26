from pydantic import BaseModel, Field

class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)

class PublishRequest(BaseModel):
    title: str = ""
    caption: str = ""
    platforms: list[str] = Field(min_length=1)
    post_type: dict[str, str] = {}
    media: list[str] = []
    account_ids: dict[str, list[str]] = Field(default_factory=dict)

class RetryRequest(BaseModel):
    platforms: list[str] | None = None
