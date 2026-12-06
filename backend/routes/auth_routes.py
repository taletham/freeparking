from fastapi import APIRouter, Depends

from backend.dependencies import get_db, get_token
from backend.schemas import LoginRequest, MfaLoginRequest, SignupRequest
from backend.services import auth_service

router = APIRouter(prefix="/auth", tags=["accounts"])


@router.post("/login")
def login(body: LoginRequest, db=Depends(get_db)):
    """Log in with a username or email. Returns {user, token}, or {mfa_required: true, mfa_token}
    if the account has two-step login on (then send the code to /auth/login/mfa)."""
    return auth_service.login(db, body.username, body.password)


@router.post("/login/mfa")
def login_mfa(body: MfaLoginRequest, db=Depends(get_db)):
    """Second step of logging in: the 6-digit code from the authenticator app. Returns {user, token}."""
    return auth_service.complete_mfa_login(db, body.mfa_token, body.code)


@router.post("/signup")
def signup(body: SignupRequest, db=Depends(get_db)):
    """Create an account (logged in right away). Returns {user, token}."""
    return auth_service.signup(db, body.username, body.email, body.password)


@router.post("/logout")
def logout(db=Depends(get_db), token=Depends(get_token)):
    auth_service.logout(db, token)
    return {"ok": True}
