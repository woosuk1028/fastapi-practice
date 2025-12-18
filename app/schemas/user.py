from pydantic import BaseModel

class UserCreate(BaseModel):
    name: str
    age: int
    password: str

class UserLogin(BaseModel):
    name: str
    password: str

class UserUpdate(BaseModel):
    id: int
    name: str
    age: int

class UserResponse(BaseModel):
    id: int
    name: str
    age: int