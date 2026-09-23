from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.api.schemas import AuthResponse, LoginRequest, PhoneNumberRequest, RegisterRequest, TelegramChatRequest, UserProfile
from app.core.security import create_access_token, hash_password, is_password_hash_outdated, verify_password
from app.db.repositories import UserRepository

router = APIRouter(prefix="/auth", tags=["auth"])
repo = UserRepository()


def _normalize_cameras(cameras: list[str]) -> list[str]:
    cleaned: list[str] = []
    for camera in cameras:
        name = camera.strip()
        if not name:
            continue
        if name not in cleaned:
            cleaned.append(name)
    return cleaned


def _to_profile(user: dict) -> UserProfile:
    cameras = [str(x).strip() for x in user.get("cameras", []) if str(x).strip()]
    if not cameras:
        cameras = [str(user.get("camera_type", "Default Camera")).strip()]

    return UserProfile(
        id=user["_id"],
        name=user["name"],
        email=user["email"],
        install_location=user["install_location"],
        camera_type=user["camera_type"],
        cameras=cameras,
        camera_count=len(cameras),
        phone_number=user.get("phone_number", ""),
        telegram_chat_id=user.get("telegram_chat_id", ""),
        created_at=user["created_at"],
    )


@router.post("/register", response_model=AuthResponse)
async def register(request: RegisterRequest) -> AuthResponse:
    email = request.email.strip().lower()
    existing = await repo.find_by_email(email)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    cameras = _normalize_cameras(request.cameras)
    if not cameras:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="At least one camera is required")

    user = await repo.create(
        {
            "name": request.name.strip(),
            "email": email,
            "password_hash": hash_password(request.password),
            "install_location": request.install_location.strip(),
            "camera_type": request.camera_type.strip(),
            "cameras": cameras,
            "phone_number": request.phone_number.strip(),
            "telegram_chat_id": request.telegram_chat_id.strip(),
        }
    )
    token = create_access_token(user_id=user["_id"], email=user["email"])
    return AuthResponse(access_token=token, user=_to_profile(user))


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest) -> AuthResponse:
    email = request.email.strip().lower()
    user = await repo.find_by_email(email)
    if not user or not verify_password(request.password, str(user.get("password_hash", ""))):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if is_password_hash_outdated(str(user.get("password_hash", ""))):
        upgraded_hash = hash_password(request.password)
        await repo.update_password_hash(user["_id"], upgraded_hash)
        user["password_hash"] = upgraded_hash

    token = create_access_token(user_id=user["_id"], email=user["email"])
    return AuthResponse(access_token=token, user=_to_profile(user))


@router.get("/me", response_model=UserProfile)
async def me(current_user: dict = Depends(get_current_user)) -> UserProfile:
    return _to_profile(current_user)


@router.put("/phone", response_model=UserProfile)
async def update_phone(request: PhoneNumberRequest, current_user: dict = Depends(get_current_user)) -> UserProfile:
    phone_number = request.phone_number.strip()
    await repo.update_phone_number(current_user["_id"], phone_number)
    current_user["phone_number"] = phone_number
    return _to_profile(current_user)


@router.put("/telegram", response_model=UserProfile)
async def update_telegram(request: TelegramChatRequest, current_user: dict = Depends(get_current_user)) -> UserProfile:
    chat_id = request.telegram_chat_id.strip()
    await repo.update_telegram_chat_id(current_user["_id"], chat_id)
    current_user["telegram_chat_id"] = chat_id
    return _to_profile(current_user)
