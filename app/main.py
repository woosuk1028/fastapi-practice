from fastapi import FastAPI
from app.api import users
from app.db.database import engine
from app.db.models import Base

app = FastAPI()

Base.metadata.create_all(bind=engine)

app.include_router(
    users.router,
    prefix="/users",
    tags=["users"],
)