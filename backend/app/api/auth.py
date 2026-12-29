from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.config import COOKIE_NAME, JWT_EXPIRE_HOURS
from app.core.database import get_db
from app.core.security import create_access_token, get_current_user, hash_password, require_admin, verify_password
from app.models.entities import AdminUser
from app.schemas.schemas import (
    LoginRequest,
    LoginResponse,
    PasswordChangeRequest,
    UserCreateRequest,
    UserOut,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.query(AdminUser).filter(AdminUser.email == payload.email.strip().lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = create_access_token(user.id, user.email, user.role)
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=JWT_EXPIRE_HOURS * 3600,
    )
    return LoginResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def me(user: AdminUser = Depends(get_current_user)):
    return UserOut.model_validate(user)


@router.post("/password")
def change_password(
    payload: PasswordChangeRequest,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(get_current_user),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"ok": True}


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), _user: AdminUser = Depends(require_admin)):
    users = db.query(AdminUser).order_by(AdminUser.created_at.asc()).all()
    return [UserOut.model_validate(u) for u in users]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(require_admin),
):
    email = payload.email.strip().lower()
    if db.query(AdminUser.id).filter(AdminUser.email == email).first():
        raise HTTPException(status_code=409, detail="A user with this email already exists.")
    new_user = AdminUser(
        email=email,
        name=payload.name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return UserOut.model_validate(new_user)


@router.delete("/users/{user_id}")
def delete_user(
    user_id: str,
    db: Session = Depends(get_db),
    current: AdminUser = Depends(require_admin),
):
    if user_id == current.id:
        raise HTTPException(status_code=400, detail="You cannot delete your own account.")
    target = db.get(AdminUser, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    db.delete(target)
    db.commit()
    return {"ok": True}
