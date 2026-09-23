from pydantic import BaseModel, Field


class PredictionResponse(BaseModel):
    label: str
    confidence: float = Field(ge=0, le=1)
    source: str = "ml_service"


class ManualAlertRequest(BaseModel):
    message: str
    severity: str = "high"


class SensitivityRequest(BaseModel):
    level: str = Field(pattern="^(low|medium|high)$")


class PhoneNumberRequest(BaseModel):
    phone_number: str = Field(pattern=r"^\+[1-9]\d{6,14}$")


class TelegramChatRequest(BaseModel):
    telegram_chat_id: str = Field(min_length=1, max_length=64)


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    install_location: str = Field(min_length=2, max_length=160)
    camera_type: str = Field(min_length=2, max_length=80)
    cameras: list[str] = Field(min_length=1, max_length=32)
    phone_number: str = Field(min_length=7, max_length=32)
    telegram_chat_id: str = Field(default="", max_length=64)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)


class UserProfile(BaseModel):
    id: str
    name: str
    email: str
    install_location: str
    camera_type: str
    cameras: list[str]
    camera_count: int
    phone_number: str
    telegram_chat_id: str
    created_at: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfile
