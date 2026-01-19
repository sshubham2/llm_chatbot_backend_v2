"""Audit logger for admin actions (file + database)."""
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.chat.storage.system_audit_store import SystemAuditStore

logger = logging.getLogger(__name__)

# Audit log file location
AUDIT_LOG_DIR = Path(__file__).parent.parent.parent / "logs"
AUDIT_LOG_FILE = AUDIT_LOG_DIR / "admin_audit.log"


class AuditLogger:
    """Dual audit logging (file + database)."""

    def __init__(self):
        # Ensure audit log directory exists
        AUDIT_LOG_DIR.mkdir(parents=True, exist_ok=True)

    def log_to_file(
        self,
        action: str,
        user_id: Optional[str],
        username: Optional[str],
        performed_by: str,
        reason: Optional[str]
    ) -> None:
        """Write audit log entry to file."""
        timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = (
            f"{timestamp} | {action} | "
            f"user_id={user_id or 'N/A'} | "
            f"username={username or 'N/A'} | "
            f"by={performed_by} | "
            f"reason={reason or 'N/A'}\n"
        )

        try:
            with open(AUDIT_LOG_FILE, "a") as f:
                f.write(log_entry)
            logger.info(f"Audit log written: {action}")
        except Exception as e:
            logger.error(f"Failed to write audit log to file: {e}")

    async def log_to_database(
        self,
        db: AsyncSession,
        action: str,
        user_id: Optional[str],
        username: Optional[str],
        performed_by: str,
        reason: Optional[str],
        source: str = "console"
    ) -> None:
        """Write audit log entry to database."""
        try:
            await SystemAuditStore.log_action(
                db=db,
                action=action,
                performed_by=performed_by,
                user_id=user_id,
                username=username,
                reason=reason,
                source=source
            )
            await db.commit()
            logger.info(f"Audit log saved to database: {action}")
        except Exception as e:
            logger.error(f"Failed to write audit log to database: {e}")
            await db.rollback()

    async def log(
        self,
        db: AsyncSession,
        action: str,
        user_id: Optional[str],
        username: Optional[str],
        performed_by: str,
        reason: Optional[str],
        source: str = "console"
    ) -> None:
        """Write audit log to both file and database."""
        # Log to file (synchronous)
        self.log_to_file(action, user_id, username, performed_by, reason)

        # Log to database (asynchronous)
        await self.log_to_database(db, action, user_id, username, performed_by, reason, source)

    def read_file_logs(self, limit: int = 100) -> list[str]:
        """Read recent audit log entries from file."""
        try:
            if not AUDIT_LOG_FILE.exists():
                return []

            with open(AUDIT_LOG_FILE, "r") as f:
                lines = f.readlines()

            # Return last N lines (most recent)
            return lines[-limit:]
        except Exception as e:
            logger.error(f"Failed to read audit log file: {e}")
            return []
