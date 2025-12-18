import secrets

def create_refresh_token() -> str:
    return secrets.token_urlsafe(48)