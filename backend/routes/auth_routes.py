from fastapi import APIRouter, Depends

from backend.dependencies import get_db, get_token
from backend.schemas import LoginRequest, SignupRequest
from backend.services import auth_service

router = APIRouter(prefix="/auth", tags=["accounts"])


@router.post("/login")
def login(body: LoginRequest, db=Depends(get_db)):
    """Log in with a username or email. Returns the user and a token for later requests."""
    user, token = auth_service.login(db, body.username, body.password)
    return {"user": user, "token": token}


@router.post("/signup")
def signup(body: SignupRequest, db=Depends(get_db)):
    """Create an account (logged in right away). Returns the user and a token."""
    user, token = auth_service.signup(db, body.username, body.email, body.password)
    return {"user": user, "token": token}


@router.post("/logout")
def logout(db=Depends(get_db), token=Depends(get_token)):
    auth_service.logout(db, token)
    return {"ok": True}
