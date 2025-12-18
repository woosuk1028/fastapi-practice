from fastapi import Depends, HTTPException
from app.core.auth import get_current_claims

def require_admin(claims: dict = Depends(get_current_claims)):
    if claims["role"] != "admin":
        raise HTTPException(status_code=4033, detail="Admin only")
    return claims