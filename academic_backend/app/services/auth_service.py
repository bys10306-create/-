from sqlalchemy.orm import Session
from fastapi import HTTPException, Depends
from app.core.security import hash_password, verify_password, create_access_token, decode_access_token
from app.models.user import User, UserRole
from app.schemas.auth import UserCreate, UserLogin


class AuthService:
    @staticmethod
    def create_user(db: Session, username: str, email: str, password: str, full_name: str | None = None, role: str = "student") -> User:
        existing = db.query(User).filter((User.username == username) | (User.email == email)).first()
        if existing:
            raise HTTPException(status_code=400, detail="Username or email already exists")

        user = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            full_name=full_name,
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def authenticate(db: Session, username: str, password: str) -> User | None:
        user = db.query(User).filter(User.username == username).first()
        if user and verify_password(password, user.password_hash):
            return user
        return None

    @staticmethod
    def get_current_user(token: str = Depends(lambda: None), db: Session = Depends(lambda: None)) -> User:
        return None