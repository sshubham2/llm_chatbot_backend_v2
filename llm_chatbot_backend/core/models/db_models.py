"""SQLAlchemy database models."""
from sqlalchemy import Column, String, Integer, Float, Boolean, Text, DateTime, JSON, ForeignKey
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func
from datetime import datetime
import uuid

Base = declarative_base()


def generate_id(prefix: str) -> str:
    """Generate a unique ID with prefix."""
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


class User(Base):
    """User account."""
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: generate_id("user"))
    username = Column(String, unique=True, nullable=False, index=True)
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    # Relationships
    api_keys = relationship("APIKey", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")
    custom_prompts = relationship("CustomPrompt", back_populates="user", cascade="all, delete-orphan")
    mcp_server_access = relationship("MCPServerAccess", foreign_keys="MCPServerAccess.user_id", cascade="all, delete-orphan")


class APIKey(Base):
    """API keys for user authentication."""
    __tablename__ = "api_keys"

    id = Column(String, primary_key=True, default=lambda: generate_id("key"))
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    key_hash = Column(String, nullable=False, unique=True, index=True)
    name = Column(String, nullable=True)  # Optional name for the key
    is_active = Column(Boolean, default=True)
    last_used = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=func.now())
    expires_at = Column(DateTime, nullable=True)  # Optional expiration

    # Relationships
    user = relationship("User", back_populates="api_keys")


class Session(Base):
    """Chat session."""
    __tablename__ = "sessions"

    id = Column(String, primary_key=True, default=lambda: generate_id("sess"))
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    system_prompt_id = Column(String, nullable=True)
    system_prompt_text = Column(Text, nullable=True)
    status = Column(String, default="active")  # active, archived, deleted
    total_tokens = Column(Integer, default=0)
    total_cost = Column(Float, default=0.0)
    message_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="sessions")
    messages = relationship("Message", back_populates="session", cascade="all, delete-orphan")


class Message(Base):
    """Chat message."""
    __tablename__ = "messages"

    id = Column(String, primary_key=True, default=lambda: generate_id("msg"))
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False, index=True)
    role = Column(String, nullable=False)  # user, assistant, system, tool
    content = Column(Text, nullable=False)
    tool_calls = Column(JSON, nullable=True)  # List of tool names used
    msg_metadata = Column(JSON, nullable=True)  # Additional metadata (renamed from metadata to avoid SQLAlchemy conflict)
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    cost = Column(Float, default=0.0)
    created_at = Column(DateTime, default=func.now())

    # Relationships
    session = relationship("Session", back_populates="messages")


class CustomPrompt(Base):
    """Custom system prompts."""
    __tablename__ = "custom_prompts"

    id = Column(String, primary_key=True, default=lambda: generate_id("prompt"))
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    is_public = Column(Boolean, default=False)
    usage_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="custom_prompts")


class MCPServerAccess(Base):
    """MCP server access grants for users."""
    __tablename__ = "mcp_server_access"

    id = Column(String, primary_key=True, default=lambda: generate_id("access"))
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    server_id = Column(String, nullable=False, index=True)
    granted_at = Column(DateTime, default=func.now())
    granted_by = Column(String, ForeignKey("users.id"), nullable=True)  # Admin who granted
    expires_at = Column(DateTime, nullable=True)
    reason = Column(Text, nullable=True)

    # Relationships
    user = relationship("User", foreign_keys=[user_id])
    granter = relationship("User", foreign_keys=[granted_by])


class AdminAuditLog(Base):
    """Audit log for admin actions via API."""
    __tablename__ = "admin_audit_log"

    id = Column(String, primary_key=True, default=lambda: generate_id("audit"))
    timestamp = Column(DateTime, default=func.now(), index=True)
    action = Column(String, nullable=False, index=True)  # GRANT_ACCESS, REVOKE_ACCESS, etc.
    admin_user_id = Column(String, ForeignKey("users.id"), nullable=False)
    target_user_id = Column(String, ForeignKey("users.id"), nullable=True)
    target_server_id = Column(String, nullable=True)
    reason = Column(Text, nullable=True)
    audit_metadata = Column(JSON, nullable=True)  # Additional context (renamed from metadata to avoid SQLAlchemy conflict)

    # Relationships
    admin_user = relationship("User", foreign_keys=[admin_user_id])
    target_user = relationship("User", foreign_keys=[target_user_id])


class SystemAuditLog(Base):
    """Audit log for system-level operations (console app)."""
    __tablename__ = "system_audit_log"

    id = Column(String, primary_key=True, default=lambda: generate_id("sysaudit"))
    timestamp = Column(DateTime, default=func.now(), index=True)
    action = Column(String, nullable=False, index=True)  # GRANT_ADMIN, REVOKE_ADMIN
    user_id = Column(String, ForeignKey("users.id"), nullable=True)
    username = Column(String, nullable=True)
    performed_by = Column(String, nullable=False)  # 'system' or admin username
    reason = Column(Text, nullable=True)
    source = Column(String, default="console")  # 'console' or 'api'

    # Relationships
    user = relationship("User", foreign_keys=[user_id])


class UserGroup(Base):
    """User groups for organizing users and managing access."""
    __tablename__ = "user_groups"

    id = Column(String, primary_key=True, default=lambda: generate_id("group"))
    name = Column(String, unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=func.now())
    created_by = Column(String, ForeignKey("users.id"), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    # Relationships
    creator = relationship("User", foreign_keys=[created_by])
    members = relationship("GroupMember", back_populates="group", cascade="all, delete-orphan")
    mcp_access = relationship("GroupMCPAccess", back_populates="group", cascade="all, delete-orphan")


class GroupMember(Base):
    """User membership in groups."""
    __tablename__ = "group_members"

    id = Column(String, primary_key=True, default=lambda: generate_id("member"))
    group_id = Column(String, ForeignKey("user_groups.id"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    added_at = Column(DateTime, default=func.now())
    added_by = Column(String, ForeignKey("users.id"), nullable=False)
    role = Column(String, default="member")  # member, manager (future use)

    # Relationships
    group = relationship("UserGroup", back_populates="members")
    user = relationship("User", foreign_keys=[user_id])
    adder = relationship("User", foreign_keys=[added_by])


class GroupMCPAccess(Base):
    """MCP server access grants for groups."""
    __tablename__ = "group_mcp_access"

    id = Column(String, primary_key=True, default=lambda: generate_id("gaccess"))
    group_id = Column(String, ForeignKey("user_groups.id"), nullable=False, index=True)
    server_id = Column(String, nullable=False, index=True)
    granted_at = Column(DateTime, default=func.now())
    granted_by = Column(String, ForeignKey("users.id"), nullable=False)
    expires_at = Column(DateTime, nullable=True)
    reason = Column(Text, nullable=True)

    # Relationships
    group = relationship("UserGroup", back_populates="mcp_access")
    granter = relationship("User", foreign_keys=[granted_by])
