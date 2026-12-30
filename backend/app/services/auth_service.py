from datetime import datetime, timedelta
from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from app.models import User, Organization, UserRole, AuditEvent
from app.schemas import UserCreate, UserUpdate, UserChangePassword, OrganizationCreate, OrganizationUpdate
from app.core.security import verify_password, get_password_hash, create_access_token, create_refresh_token
from app.core.config import settings


class AuthService:
    def __init__(self, db: Session):
        self.db = db

    def authenticate_user(self, email: str, password: str) -> Optional[User]:
        user = self.db.query(User).filter(User.email == email).first()
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= 5:
                user.locked_until = datetime.utcnow() + timedelta(minutes=15)
            self.db.commit()
            return None
        if user.locked_until and user.locked_until > datetime.utcnow():
            return None
        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login = datetime.utcnow()
        self.db.commit()
        return user

    def create_tokens(self, user: User) -> dict:
        access_token = create_access_token(data={"sub": user.id})
        refresh_token = create_refresh_token(data={"sub": user.id})
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer"
        }

    def refresh_tokens(self, refresh_token: str) -> Optional[dict]:
        from app.core.security import decode_token
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            return None
        user_id = payload.get("sub")
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user or not user.is_active:
            return None
        return self.create_tokens(user)

    def change_password(self, user: User, current_password: str, new_password: str) -> bool:
        if not verify_password(current_password, user.hashed_password):
            return False
        user.hashed_password = get_password_hash(new_password)
        self.db.commit()
        return True


class UserService:
    def __init__(self, db: Session):
        self.db = db

    def create_user(self, user_data: UserCreate, created_by: Optional[User] = None) -> User:
        if self.db.query(User).filter(User.email == user_data.email).first():
            raise ValueError("Email already registered")
        if user_data.national_id and self.db.query(User).filter(User.national_id == user_data.national_id).first():
            raise ValueError("National ID already registered")
        
        hashed_password = get_password_hash(user_data.password)
        user = User(
            email=user_data.email,
            hashed_password=hashed_password,
            full_name=user_data.full_name,
            full_name_en=user_data.full_name_en,
            phone=user_data.phone,
            national_id=user_data.national_id,
            date_of_birth=user_data.date_of_birth,
            gender=user_data.gender,
            role=user_data.role,
            organization_id=user_data.organization_id,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        
        self._log_audit(created_by, "user_created", "user", user.id, f"Created user {user.email}")
        return user

    def get_user(self, user_id: int) -> Optional[User]:
        return self.db.query(User).filter(User.id == user_id).first()

    def get_user_by_email(self, email: str) -> Optional[User]:
        return self.db.query(User).filter(User.email == email).first()

    def list_users(
        self,
        organization_id: Optional[int] = None,
        role: Optional[UserRole] = None,
        is_active: Optional[bool] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> tuple:
        query = self.db.query(User)
        if organization_id:
            query = query.filter(User.organization_id == organization_id)
        if role:
            query = query.filter(User.role == role)
        if is_active is not None:
            query = query.filter(User.is_active == is_active)
        if search:
            like = f"%{search}%"
            query = query.filter(
                or_(User.full_name.ilike(like), User.email.ilike(like), User.full_name_en.ilike(like))
            )
        total = query.count()
        users = query.offset((page - 1) * page_size).limit(page_size).all()
        return users, total

    def update_user(self, user_id: int, user_data: UserUpdate, updated_by: Optional[User] = None) -> Optional[User]:
        user = self.get_user(user_id)
        if not user:
            return None
        
        update_data = user_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(user, field, value)
        user.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(user)
        
        self._log_audit(updated_by, "user_updated", "user", user.id, f"Updated user {user.email}")
        return user

    def deactivate_user(self, user_id: int, deactivated_by: Optional[User] = None) -> bool:
        user = self.get_user(user_id)
        if not user:
            return False
        user.is_active = False
        self.db.commit()
        self._log_audit(deactivated_by, "user_deactivated", "user", user.id, f"Deactivated user {user.email}")
        return True

    def _log_audit(self, user: Optional[User], action: str, resource_type: str, resource_id: int, details: str):
        if user:
            audit = AuditEvent(
                user_id=user.id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                details=details,
                success=True
            )
            self.db.add(audit)
            self.db.commit()


class OrganizationService:
    def __init__(self, db: Session):
        self.db = db

    def create_organization(self, org_data: OrganizationCreate, created_by: Optional[User] = None) -> Organization:
        if self.db.query(Organization).filter(Organization.code == org_data.code).first():
            raise ValueError("Organization code already exists")
        if self.db.query(Organization).filter(Organization.name == org_data.name).first():
            raise ValueError("Organization name already exists")
        
        org = Organization(
            name=org_data.name,
            name_en=org_data.name_en,
            code=org_data.code,
            description=org_data.description,
        )
        self.db.add(org)
        self.db.commit()
        self.db.refresh(org)
        
        if created_by:
            audit = AuditEvent(
                user_id=created_by.id,
                action="organization_created",
                resource_type="organization",
                resource_id=org.id,
                details=f"Created organization {org.name}",
                success=True
            )
            self.db.add(audit)
            self.db.commit()
        return org

    def get_organization(self, org_id: int) -> Optional[Organization]:
        return self.db.query(Organization).filter(Organization.id == org_id).first()

    def list_organizations(self, is_active: Optional[bool] = None, page: int = 1, page_size: int = 20) -> tuple:
        query = self.db.query(Organization)
        if is_active is not None:
            query = query.filter(Organization.is_active == is_active)
        total = query.count()
        orgs = query.offset((page - 1) * page_size).limit(page_size).all()
        return orgs, total

    def update_organization(self, org_id: int, org_data: OrganizationUpdate, updated_by: Optional[User] = None) -> Optional[Organization]:
        org = self.get_organization(org_id)
        if not org:
            return None
        
        update_data = org_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(org, field, value)
        org.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(org)
        
        if updated_by:
            audit = AuditEvent(
                user_id=updated_by.id,
                action="organization_updated",
                resource_type="organization",
                resource_id=org.id,
                details=f"Updated organization {org.name}",
                success=True
            )
            self.db.add(audit)
            self.db.commit()
        return org