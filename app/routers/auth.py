from fastapi import APIRouter, HTTPException, status

from app.auth import authenticate, create_access_token
from app.schemas import LoginRequest, TokenOut

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post("/login", response_model=TokenOut)
def login(payload: LoginRequest):
    """Obtiene un token JWT (solo necesario si `AUTH_ENABLED=true`)."""
    if not authenticate(payload.username, payload.password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciales incorrectas")
    return TokenOut(access_token=create_access_token(payload.username))
