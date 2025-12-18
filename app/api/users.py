from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.models import User, RefreshToken
from app.schemas.user import UserCreate, UserLogin, UserUpdate, UserResponse
from app.schemas.auth import TokenRefreshRequest
from app.core.password import hash_password, verify_password
from app.core.security import create_access_token
from app.core.auth import get_current_user_id, get_current_claims
from app.core.permissions import require_admin
from app.core.tokens import create_refresh_token

REFRESH_EXPIRE_DAYS = 14

public_router = APIRouter()
router = APIRouter(dependencies=[Depends(get_current_claims)])

@router.get("/", response_model=list[UserResponse])
def list_users(db: Session = Depends(get_db)):
    return db.query(User).all()

@router.post("/", response_model=UserResponse, status_code=201)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    user = User(name=payload.name, age=payload.age)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@router.get("/{user_id}", response_model=UserResponse)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found")
    return user

@public_router.post("/signup", response_model=UserResponse)
def signup(payload: UserCreate, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.name == payload.name).first()
    if existing:
        raise HTTPException(409, "User already exists")

    user = User(
        name=payload.name,
        age=payload.age,
        password=hash_password(payload.password)
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@public_router.post("/login")
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.name == payload.name).first()
    if not user or not verify_password(payload.password, user.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    access = create_access_token({"sub": str(user.id), "role": user.role})

    refresh = create_refresh_token()
    rt = RefreshToken(
        user_id=user.id,
        token=refresh,
        expires_at=datetime.utcnow() + timedelta(days=REFRESH_EXPIRE_DAYS),
    )
    db.add(rt)
    db.commit()

    return {"access_token": access, "refresh_token": refresh, "token_type": "bearer"}

@router.get("/me")
def me(claims: dict = Depends(get_current_claims)):
    return {"user_id": claims["user_id"], "role": claims["role"]}

@router.get("/admin/health")
def admin_health(claims: dict = Depends(require_admin)):
    return {"ok": True, "admin_user_id": claims["user_id"]}

@router.put("/{user_id}")
def update_user(user_id: int, payload: UserUpdate, claims: dict = Depends(get_current_claims), db: Session = Depends(get_db)):
    if claims["user_id"] != user_id and claims["role"] != "admin":
        raise HTTPException(status_code=403, detail="Forbidden")
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found")
    
    if payload.name is not None:
        user.name = payload.name
    if payload.age is not None:
        user.age = payload.age

    db.commit()
    db.refresh(user)
    return user

@public_router.post("/token/refresh")
def refresh_token(payload: TokenRefreshRequest, db: Session = Depends(get_db)):
    rt = db.query(RefreshToken).filter(RefreshToken.token == payload.refresh_token).first()
    if not rt:
        raise HTTPException(401, "Invalid refresh token")
    
    if rt.revoked_at is not None:
        raise HTTPException(401, "Refresh token revoked")
    
    if rt.expires_at < datetime.utcnow():
        raise HTTPException(401, "Refresh token expired")
    
    user = db.query(User).filter(User.id == rt.user_id).first()
    if not user:
        raise HTTPException(401, "User not found")
    
    rt.revoked_at = datetime.utcnow()

    new_refresh = create_refresh_token()
    new_rt = RefreshToken(
        user_id=user.id,
        token=new_refresh,
        expires_at=datetime.utcnow() + timedelta(days=REFRESH_EXPIRE_DAYS),
        revoked_at=None,
    )
    db.add(new_rt)

    new_access = create_access_token({"sub": str(user.id), "role": user.role})

    db.commit()

    return {"access_token": new_access, "refresh_token": new_refresh, "token_type": "bearer"}

@router.post("/logout")
def logout(payload: TokenRefreshRequest, db: Session = Depends(get_db)):
    rt = db.query(RefreshToken).filter(RefreshToken.token == payload.refresh_token).first()
    if not rt:
        raise HTTPException(401, "Invalid refresh token")
    
    if rt.revoked_at is None:
        rt.revoked_at = datetime.utcnow()
        db.commit()

    return {"message": "logged out"}

@router.post("/logout/all")
def logout_all(
    claims: dict = Depends(get_current_claims),
    db: Session = Depends(get_db),
):
    now = datetime.utcnow()

    db.query(RefreshToken).filter(
        RefreshToken.user_id == claims["user_id"],
        RefreshToken.revoked_at.is_(None),
    ).update({"revoked_at": now})

    db.commit()
    return {"message": "logged out from all devices"}