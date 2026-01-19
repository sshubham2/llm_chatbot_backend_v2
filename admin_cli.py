#!/usr/bin/env python3
"""Admin CLI tool for managing admin roles and system operations."""
import asyncio
import sys
import argparse
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from llm_chatbot_backend.admin.admin_manager import AdminManager
from llm_chatbot_backend.admin.audit_logger import AuditLogger
from llm_chatbot_backend.chat.storage.database import get_database
from llm_chatbot_backend.chat.storage.system_audit_store import SystemAuditStore
from llm_chatbot_backend.chat.storage.group_store import GroupStore
from llm_chatbot_backend.chat.storage.user_store import UserStore


async def grant_admin_command(args):
    """Grant admin role to a user."""
    db_instance = get_database()

    # Create tables if they don't exist
    await db_instance.create_tables()

    async with db_instance.get_session() as db:
        manager = AdminManager()

        # Confirmation prompt
        if not args.confirm and not args.yes:
            print(f"\n⚠️  You are about to grant admin privileges to: {args.username}")
            print(f"Reason: {args.reason}")
            response = input("\nAre you sure? (yes/no): ")
            if response.lower() != "yes":
                print("Operation cancelled.")
                return

        success, message = await manager.grant_admin(
            db=db,
            username=args.username,
            reason=args.reason,
            performed_by="console"
        )

        if success:
            print(f"✓ {message}")
        else:
            print(f"✗ {message}")
            sys.exit(1)


async def revoke_admin_command(args):
    """Revoke admin role from a user."""
    db_instance = get_database()

    async with db_instance.get_session() as db:
        manager = AdminManager()

        # Confirmation prompt
        if not args.confirm and not args.yes:
            print(f"\n⚠️  You are about to revoke admin privileges from: {args.username}")
            print(f"Reason: {args.reason}")
            response = input("\nAre you sure? (yes/no): ")
            if response.lower() != "yes":
                print("Operation cancelled.")
                return

        success, message = await manager.revoke_admin(
            db=db,
            username=args.username,
            reason=args.reason,
            performed_by="console"
        )

        if success:
            print(f"✓ {message}")
        else:
            print(f"✗ {message}")
            sys.exit(1)


async def list_admins_command(args):
    """List all admin users."""
    db_instance = get_database()

    async with db_instance.get_session() as db:
        manager = AdminManager()
        admins = await manager.list_admins(db)

        if not admins:
            print("No admin users found.")
            return

        print(f"\n{'Username':<25} {'Email':<35} {'Created':<20}")
        print("-" * 80)
        for admin in admins:
            created = admin.created_at.strftime("%Y-%m-%d %H:%M:%S") if admin.created_at else "N/A"
            print(f"{admin.username:<25} {admin.email:<35} {created:<20}")
        print(f"\nTotal: {len(admins)} admin(s)")


async def audit_log_command(args):
    """View audit logs."""
    audit_logger = AuditLogger()

    if args.source == "file":
        # Read from file
        logs = audit_logger.read_file_logs(limit=args.limit)
        if not logs:
            print("No audit logs found in file.")
            return

        print(f"\n=== Audit Log (File) - Last {len(logs)} entries ===\n")
        for log in logs:
            print(log.strip())

    elif args.source == "database":
        # Read from database
        db_instance = get_database()
        async with db_instance.get_session() as db:
            logs = await SystemAuditStore.get_logs(
                db=db,
                limit=args.limit,
                action=args.action,
                user_id=args.user_id
            )

            if not logs:
                print("No audit logs found in database.")
                return

            print(f"\n=== Audit Log (Database) - {len(logs)} entries ===\n")
            print(f"{'Timestamp':<20} {'Action':<20} {'Username':<20} {'Performed By':<15} {'Reason':<30}")
            print("-" * 105)
            for log in logs:
                timestamp = log.timestamp.strftime("%Y-%m-%d %H:%M:%S") if log.timestamp else "N/A"
                print(f"{timestamp:<20} {log.action:<20} {log.username or 'N/A':<20} {log.performed_by:<15} {log.reason or 'N/A':<30}")

    else:
        # Both sources
        print("\n=== File Logs ===")
        file_logs = audit_logger.read_file_logs(limit=args.limit)
        for log in file_logs:
            print(log.strip())

        print("\n=== Database Logs ===")
        db_instance = get_database()
        async with db_instance.get_session() as db:
            db_logs = await SystemAuditStore.get_logs(db=db, limit=args.limit)
            for log in db_logs:
                timestamp = log.timestamp.strftime("%Y-%m-%d %H:%M:%S") if log.timestamp else "N/A"
                print(f"{timestamp} | {log.action} | {log.username or 'N/A'} | by={log.performed_by} | {log.reason or 'N/A'}")


async def db_migrate_command(args):
    """Create/migrate database tables."""
    db_instance = get_database()
    await db_instance.create_tables()
    print("✓ Database tables created/updated successfully")


# ==================== Group Management Commands ====================

async def create_group_command(args):
    """Create a new group."""
    db_instance = get_database()
    await db_instance.create_tables()

    async with db_instance.get_session() as db:
        # Get admin user (required)
        user_store = UserStore()
        admin = await user_store.get_user_by_username(db, args.admin_username)
        if not admin:
            print(f"✗ Admin user not found: {args.admin_username}")
            sys.exit(1)

        if not admin.is_admin:
            print(f"✗ User {args.admin_username} is not an admin")
            sys.exit(1)

        # Create group
        group_store = GroupStore()
        try:
            group = await group_store.create_group(
                db=db,
                name=args.name,
                description=args.description,
                created_by=admin.id
            )
            await db.commit()
            print(f"✓ Group created: {group.name} (ID: {group.id})")
        except ValueError as e:
            print(f"✗ {e}")
            sys.exit(1)


async def list_groups_command(args):
    """List all groups."""
    db_instance = get_database()

    async with db_instance.get_session() as db:
        group_store = GroupStore()
        groups = await group_store.list_groups(db, limit=args.limit)

        if not groups:
            print("No groups found.")
            return

        print(f"\n{'Group Name':<30} {'ID':<20} {'Members':<10} {'Servers':<10} {'Created':<20}")
        print("-" * 90)
        for group in groups:
            members = await group_store.list_group_members(db, group.id)
            servers = await group_store.list_group_servers(db, group.id, include_expired=False)
            created = group.created_at.strftime("%Y-%m-%d %H:%M:%S") if group.created_at else "N/A"
            print(f"{group.name:<30} {group.id:<20} {len(members):<10} {len(servers):<10} {created:<20}")

        print(f"\nTotal: {len(groups)} group(s)")


async def add_member_command(args):
    """Add user to group."""
    db_instance = get_database()

    async with db_instance.get_session() as db:
        # Get admin user
        user_store = UserStore()
        admin = await user_store.get_user_by_username(db, args.admin_username)
        if not admin or not admin.is_admin:
            print(f"✗ Admin user not found or not an admin: {args.admin_username}")
            sys.exit(1)

        # Get target user
        user = await user_store.get_user_by_username(db, args.username)
        if not user:
            print(f"✗ User not found: {args.username}")
            sys.exit(1)

        # Add to group
        group_store = GroupStore()
        try:
            await group_store.add_member(
                db=db,
                group_id=args.group_id,
                user_id=user.id,
                added_by=admin.id
            )
            await db.commit()
            print(f"✓ Added {user.username} to group {args.group_id}")
        except ValueError as e:
            print(f"✗ {e}")
            sys.exit(1)


async def remove_member_command(args):
    """Remove user from group."""
    db_instance = get_database()

    async with db_instance.get_session() as db:
        # Get user
        user_store = UserStore()
        user = await user_store.get_user_by_username(db, args.username)
        if not user:
            print(f"✗ User not found: {args.username}")
            sys.exit(1)

        # Remove from group
        group_store = GroupStore()
        try:
            await group_store.remove_member(db, args.group_id, user.id)
            await db.commit()
            print(f"✓ Removed {user.username} from group {args.group_id}")
        except ValueError as e:
            print(f"✗ {e}")
            sys.exit(1)


async def grant_group_access_command(args):
    """Grant MCP server access to a group."""
    db_instance = get_database()

    async with db_instance.get_session() as db:
        # Get admin user
        user_store = UserStore()
        admin = await user_store.get_user_by_username(db, args.admin_username)
        if not admin or not admin.is_admin:
            print(f"✗ Admin user not found or not an admin: {args.admin_username}")
            sys.exit(1)

        # Grant access
        group_store = GroupStore()
        try:
            await group_store.grant_group_access(
                db=db,
                group_id=args.group_id,
                server_id=args.server_id,
                granted_by=admin.id,
                reason=args.reason
            )
            await db.commit()
            print(f"✓ Granted group {args.group_id} access to server {args.server_id}")
        except ValueError as e:
            print(f"✗ {e}")
            sys.exit(1)


async def revoke_group_access_command(args):
    """Revoke MCP server access from a group."""
    db_instance = get_database()

    async with db_instance.get_session() as db:
        # Revoke access
        group_store = GroupStore()
        try:
            await group_store.revoke_group_access(db, args.group_id, args.server_id)
            await db.commit()
            print(f"✓ Revoked group {args.group_id} access to server {args.server_id}")
        except ValueError as e:
            print(f"✗ {e}")
            sys.exit(1)


async def list_group_members_command(args):
    """List members of a group."""
    db_instance = get_database()

    async with db_instance.get_session() as db:
        group_store = GroupStore()
        try:
            group = await group_store.get_group(db, args.group_id)
            members = await group_store.list_group_members(db, args.group_id)

            if not members:
                print(f"Group '{group.name}' has no members.")
                return

            print(f"\nMembers of group '{group.name}':")
            print(f"{'Username':<25} {'Email':<35} {'Role':<10} {'Added':<20}")
            print("-" * 90)
            for member in members:
                added = member.added_at.strftime("%Y-%m-%d %H:%M:%S") if member.added_at else "N/A"
                print(f"{member.user.username:<25} {member.user.email:<35} {member.role:<10} {added:<20}")

            print(f"\nTotal: {len(members)} member(s)")

        except ValueError as e:
            print(f"✗ {e}")
            sys.exit(1)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Admin CLI for LLM Chatbot Backend",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Grant admin role
  python admin_cli.py grant-admin --username admin@example.com --reason "Initial admin setup"

  # Revoke admin role
  python admin_cli.py revoke-admin --username user@example.com --reason "Left organization"

  # List all admins
  python admin_cli.py list-admins

  # View audit logs
  python admin_cli.py audit-log --limit 50
  python admin_cli.py audit-log --source file
  python admin_cli.py audit-log --action GRANT_ADMIN

  # Create database tables
  python admin_cli.py db-migrate

  # Group management
  python admin_cli.py create-group --name "Engineering" --description "Engineering team" --admin admin@example.com
  python admin_cli.py list-groups
  python admin_cli.py add-member --group-id group-xxx --username user@example.com --admin admin@example.com
  python admin_cli.py grant-group-access --group-id group-xxx --server-id postgres --admin admin@example.com
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # grant-admin command
    grant_parser = subparsers.add_parser("grant-admin", help="Grant admin role to a user")
    grant_parser.add_argument("--username", required=True, help="Username or email")
    grant_parser.add_argument("--reason", required=True, help="Reason for granting admin")
    grant_parser.add_argument("--confirm", "--yes", "-y", action="store_true", help="Skip confirmation prompt")

    # revoke-admin command
    revoke_parser = subparsers.add_parser("revoke-admin", help="Revoke admin role from a user")
    revoke_parser.add_argument("--username", required=True, help="Username or email")
    revoke_parser.add_argument("--reason", required=True, help="Reason for revoking admin")
    revoke_parser.add_argument("--confirm", "--yes", "-y", action="store_true", help="Skip confirmation prompt")

    # list-admins command
    subparsers.add_parser("list-admins", help="List all admin users")

    # audit-log command
    audit_parser = subparsers.add_parser("audit-log", help="View audit logs")
    audit_parser.add_argument("--limit", type=int, default=50, help="Number of log entries to show")
    audit_parser.add_argument("--source", choices=["file", "database", "both"], default="both", help="Log source")
    audit_parser.add_argument("--action", help="Filter by action type (GRANT_ADMIN, REVOKE_ADMIN, etc.)")
    audit_parser.add_argument("--user-id", help="Filter by user ID")

    # db-migrate command
    subparsers.add_parser("db-migrate", help="Create/migrate database tables")

    # Group management commands
    group_create_parser = subparsers.add_parser("create-group", help="Create a new group")
    group_create_parser.add_argument("--name", required=True, help="Group name")
    group_create_parser.add_argument("--description", help="Group description")
    group_create_parser.add_argument("--admin", dest="admin_username", required=True, help="Admin username")

    group_list_parser = subparsers.add_parser("list-groups", help="List all groups")
    group_list_parser.add_argument("--limit", type=int, default=100, help="Maximum groups to show")

    add_member_parser = subparsers.add_parser("add-member", help="Add user to group")
    add_member_parser.add_argument("--group-id", required=True, help="Group ID")
    add_member_parser.add_argument("--username", required=True, help="Username to add")
    add_member_parser.add_argument("--admin", dest="admin_username", required=True, help="Admin username")

    remove_member_parser = subparsers.add_parser("remove-member", help="Remove user from group")
    remove_member_parser.add_argument("--group-id", required=True, help="Group ID")
    remove_member_parser.add_argument("--username", required=True, help="Username to remove")

    grant_group_parser = subparsers.add_parser("grant-group-access", help="Grant MCP server access to group")
    grant_group_parser.add_argument("--group-id", required=True, help="Group ID")
    grant_group_parser.add_argument("--server-id", required=True, help="MCP server ID")
    grant_group_parser.add_argument("--reason", help="Reason for grant")
    grant_group_parser.add_argument("--admin", dest="admin_username", required=True, help="Admin username")

    revoke_group_parser = subparsers.add_parser("revoke-group-access", help="Revoke MCP server access from group")
    revoke_group_parser.add_argument("--group-id", required=True, help="Group ID")
    revoke_group_parser.add_argument("--server-id", required=True, help="MCP server ID")

    list_members_parser = subparsers.add_parser("list-group-members", help="List members of a group")
    list_members_parser.add_argument("--group-id", required=True, help="Group ID")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Execute command
    if args.command == "grant-admin":
        asyncio.run(grant_admin_command(args))
    elif args.command == "revoke-admin":
        asyncio.run(revoke_admin_command(args))
    elif args.command == "list-admins":
        asyncio.run(list_admins_command(args))
    elif args.command == "audit-log":
        asyncio.run(audit_log_command(args))
    elif args.command == "db-migrate":
        asyncio.run(db_migrate_command(args))
    elif args.command == "create-group":
        asyncio.run(create_group_command(args))
    elif args.command == "list-groups":
        asyncio.run(list_groups_command(args))
    elif args.command == "add-member":
        asyncio.run(add_member_command(args))
    elif args.command == "remove-member":
        asyncio.run(remove_member_command(args))
    elif args.command == "grant-group-access":
        asyncio.run(grant_group_access_command(args))
    elif args.command == "revoke-group-access":
        asyncio.run(revoke_group_access_command(args))
    elif args.command == "list-group-members":
        asyncio.run(list_group_members_command(args))


if __name__ == "__main__":
    main()
