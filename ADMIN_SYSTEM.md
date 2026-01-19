# Admin System & MCP Access Control

## Overview

Comprehensive admin management system with user-level MCP server access control.

---

## Features

### 1. Admin Role Management
- Grant/revoke admin privileges via console app (requires server access)
- Admin users have full system access
- Dual audit logging (file + database)

### 2. MCP Server Access Control
- **Public servers**: All authenticated users can access
- **Restricted servers**: Only users with explicit grants
- **Admin override**: Admins can access all servers
- User-level access grants with optional expiration

### 3. Audit Logging
- **File logs**: `logs/admin_audit.log` (console operations)
- **Database logs**: Admin API actions and system operations
- Searchable and filterable audit trails

---

## Database Schema

### New Tables

```sql
-- Admin flag on users
ALTER TABLE users ADD COLUMN is_admin BOOLEAN DEFAULT FALSE;

-- MCP server access grants
CREATE TABLE mcp_server_access (
    id VARCHAR PRIMARY KEY,
    user_id VARCHAR REFERENCES users(id),
    server_id VARCHAR,
    granted_at TIMESTAMP,
    granted_by VARCHAR REFERENCES users(id),
    expires_at TIMESTAMP,
    reason TEXT,
    UNIQUE(user_id, server_id)
);

-- Admin action audit log
CREATE TABLE admin_audit_log (
    id VARCHAR PRIMARY KEY,
    timestamp TIMESTAMP,
    action VARCHAR,
    admin_user_id VARCHAR REFERENCES users(id),
    target_user_id VARCHAR,
    target_server_id VARCHAR,
    reason TEXT,
    metadata JSONB
);

-- System-level audit log
CREATE TABLE system_audit_log (
    id VARCHAR PRIMARY KEY,
    timestamp TIMESTAMP,
    action VARCHAR,
    user_id VARCHAR REFERENCES users(id),
    username VARCHAR,
    performed_by VARCHAR,
    reason TEXT,
    source VARCHAR DEFAULT 'console'
);
```

---

## Console App (admin_cli.py)

### Installation
```bash
# Already in project root
chmod +x admin_cli.py
```

### Commands

#### Grant Admin Role
```bash
python admin_cli.py grant-admin \
  --username admin@example.com \
  --reason "Initial admin setup" \
  --confirm
```

#### Revoke Admin Role
```bash
python admin_cli.py revoke-admin \
  --username user@example.com \
  --reason "Left organization" \
  --confirm
```

#### List All Admins
```bash
python admin_cli.py list-admins
```

#### View Audit Logs
```bash
# View last 50 file logs
python admin_cli.py audit-log --limit 50 --source file

# View database logs
python admin_cli.py audit-log --source database

# Filter by action
python admin_cli.py audit-log --action GRANT_ADMIN

# Both sources
python admin_cli.py audit-log
```

#### Create Database Tables
```bash
python admin_cli.py db-migrate
```

---

## Admin API Endpoints

All admin endpoints require `is_admin=true` on the user account.

### MCP Access Management

#### Grant Server Access
```http
POST /admin/mcp/grant
Authorization: Bearer {admin_api_key}

{
  "username": "developer@example.com",
  "server_id": "postgres",
  "reason": "Developer needs DB access for analytics",
  "expires_at": "2025-12-31T23:59:59Z"  // optional
}
```

#### Revoke Server Access
```http
DELETE /admin/mcp/revoke
Authorization: Bearer {admin_api_key}

{
  "username": "developer@example.com",
  "server_id": "postgres",
  "reason": "Project completed"
}
```

#### List User's Server Access
```http
GET /admin/mcp/access/users/{user_id}?include_expired=false
Authorization: Bearer {admin_api_key}
```

#### List Server's User Access
```http
GET /admin/mcp/access/servers/{server_id}?include_expired=false
Authorization: Bearer {admin_api_key}
```

#### List All Access Grants
```http
GET /admin/mcp/access/all?limit=100&offset=0
Authorization: Bearer {admin_api_key}
```

### User Management

#### List All Users
```http
GET /admin/users?limit=100&offset=0
Authorization: Bearer {admin_api_key}
```

#### Get User Details
```http
GET /admin/users/{user_id}
Authorization: Bearer {admin_api_key}
```

#### Activate User
```http
PUT /admin/users/{user_id}/activate
Authorization: Bearer {admin_api_key}
```

#### Deactivate User
```http
PUT /admin/users/{user_id}/deactivate
Authorization: Bearer {admin_api_key}
```

### Audit Logs

#### View Admin Actions
```http
GET /admin/audit/admin-actions?limit=100&action=GRANT_MCP_ACCESS
Authorization: Bearer {admin_api_key}
```

#### View MCP Access Logs
```http
GET /admin/audit/mcp-access?limit=100&server_id=postgres
Authorization: Bearer {admin_api_key}
```

#### View System Logs
```http
GET /admin/audit/system?limit=100&action=GRANT_ADMIN
Authorization: Bearer {admin_api_key}
```

---

## MCP Server Configuration

### YAML Config (config/mcp_servers.yaml)

```yaml
servers:
  # Public server - all users can access
  - id: "tavily"
    name: "Tavily Web Search"
    transport: "streamable_http"
    endpoint: "https://mcp.tavily.com/mcp/?tavilyApiKey=${TAVILY_API_KEY}"
    enabled: true
    access_level: "public"  # <-- Access level

  # Restricted server - explicit grants only
  - id: "postgres"
    name: "PostgreSQL Database"
    transport: "stdio"
    endpoint: "npx"
    args: ["-y", "@modelcontextprotocol/server-postgres"]
    enabled: false
    access_level: "restricted"  # <-- Access level
```

### Access Levels
- **`public`**: All authenticated users can access (default if not specified)
- **`restricted`**: Only users with explicit grants in `mcp_server_access` table

---

## Access Control Flow

### User Views MCP Servers (GET /mcp/servers)

1. User authenticates with API key
2. System checks if user is admin:
   - **Yes**: Return all servers
   - **No**: Continue to step 3
3. For each server in config:
   - If `access_level: public` → Include in response
   - If `access_level: restricted`:
     - Check `mcp_server_access` table for grant
     - Check if grant is expired
     - Include only if valid grant exists
4. Return filtered server list

### Admin Grants Access

1. Admin calls `POST /admin/mcp/grant`
2. System verifies admin privileges (403 if not admin)
3. Creates record in `mcp_server_access` table
4. Logs action to `admin_audit_log` table
5. User can now access the restricted server

---

## Usage Examples

### Scenario 1: Make First Admin

```bash
# On server (requires shell access)
cd /home/shubh/projects/llm_chatbot_backend
python admin_cli.py grant-admin \
  --username admin@company.com \
  --reason "Initial admin setup" \
  --confirm

# Output:
# ✓ Admin role granted to admin@company.com
# Audit log: logs/admin_audit.log
```

### Scenario 2: Grant DB Access to Developer

```bash
# Admin uses API
curl -X POST http://localhost:8000/admin/mcp/grant \
  -H "Authorization: Bearer ${ADMIN_API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "dev@company.com",
    "server_id": "postgres",
    "reason": "Analytics project",
    "expires_at": "2025-12-31T23:59:59Z"
  }'

# Response:
# {
#   "status": "granted",
#   "user_id": "user-abc123",
#   "username": "dev@company.com",
#   "server_id": "postgres",
#   "access_id": "access-xyz789"
# }
```

### Scenario 3: Developer Views Their Servers

```bash
# Developer calls API
curl -X GET http://localhost:8000/mcp/servers \
  -H "Authorization: Bearer ${DEV_API_KEY}"

# Response:
# {
#   "servers": [
#     {
#       "server_id": "tavily",
#       "name": "Tavily Web Search",
#       "access_level": "public",
#       "connected": true,
#       ...
#     },
#     {
#       "server_id": "postgres",
#       "name": "PostgreSQL Database",
#       "access_level": "restricted",
#       "connected": false,
#       ...
#     }
#   ]
# }
```

### Scenario 4: View Audit Trail

```bash
# Console app - file logs
python admin_cli.py audit-log --limit 20

# API - database logs
curl -X GET http://localhost:8000/admin/audit/mcp-access?limit=50 \
  -H "Authorization: Bearer ${ADMIN_API_KEY}"
```

---

## File Structure

```
llm_chatbot_backend/
├── admin_cli.py                         # Console app
├── logs/
│   └── admin_audit.log                  # File audit log
├── llm_chatbot_backend/
│   ├── admin/
│   │   ├── __init__.py
│   │   ├── admin_manager.py             # Admin role operations
│   │   └── audit_logger.py              # Dual logging (file + DB)
│   ├── api/
│   │   ├── dependencies/
│   │   │   └── admin_deps.py            # require_admin dependency
│   │   └── routes/
│   │       └── admin/
│   │           ├── mcp_access.py        # MCP access endpoints
│   │           ├── users.py             # User management
│   │           └── audit.py             # Audit log viewing
│   └── chat/
│       └── storage/
│           ├── mcp_access_store.py      # MCP access CRUD
│           ├── admin_audit_store.py     # Admin audit CRUD
│           └── system_audit_store.py    # System audit CRUD
└── config/
    └── mcp_servers.yaml                 # Server config with access_level
```

---

## Security Features

1. **Admin Role Assignment**:
   - Only via console app (requires server access)
   - Cannot grant admin via API (bootstrap problem solved)

2. **Audit Trail**:
   - All admin actions logged
   - Immutable database records
   - File logs for offline review

3. **Access Grants**:
   - Explicit per-user, per-server
   - Optional expiration dates
   - Tracked by granting admin

4. **Admin Override**:
   - Admins see all servers
   - Cannot deactivate own account

---

## Migration Steps

### For Existing Deployment

```bash
# 1. Create new database tables
python admin_cli.py db-migrate

# 2. Make first admin
python admin_cli.py grant-admin \
  --username your@email.com \
  --reason "Initial admin" \
  --confirm

# 3. Update mcp_servers.yaml (add access_level to each server)

# 4. Restart application
# (Tables will be auto-created on startup if they don't exist)

# 5. Grant access to users as needed
curl -X POST http://localhost:8000/admin/mcp/grant ...
```

---

## Testing

```bash
# 1. Test console app
python admin_cli.py list-admins
python admin_cli.py audit-log

# 2. Test admin API (need admin user)
# Get admin API key first
curl -X POST http://localhost:8000/auth/login \
  -d '{"username":"admin@example.com","password":"..."}' \
  -H "Content-Type: application/json"

# 3. Test access control
# Regular user should only see public servers
curl -X GET http://localhost:8000/mcp/servers \
  -H "Authorization: Bearer ${USER_API_KEY}"

# Admin should see all servers
curl -X GET http://localhost:8000/mcp/servers \
  -H "Authorization: Bearer ${ADMIN_API_KEY}"
```

---

## Troubleshooting

### Issue: No admin users exist
**Solution**: Use console app to grant first admin:
```bash
python admin_cli.py grant-admin --username admin@example.com --reason "Bootstrap" --confirm
```

### Issue: User can't see restricted server
**Solution**: Admin must grant access:
```bash
curl -X POST http://localhost:8000/admin/mcp/grant \
  -H "Authorization: Bearer ${ADMIN_API_KEY}" \
  -d '{"username":"user@example.com","server_id":"postgres","reason":"..."}'
```

### Issue: Audit logs not showing
**Solution**: Check both sources:
```bash
# File logs
cat logs/admin_audit.log

# Database logs
python admin_cli.py audit-log --source database
```

---

## Future Enhancements

1. **Role-Based Access Control (RBAC)**:
   - Add roles table (admin, developer, analyst, etc.)
   - Assign servers to roles instead of individuals
   - More scalable for large organizations

2. **Access Request Workflow**:
   - Users request access via API
   - Admins approve/deny via admin panel
   - Email notifications

3. **Temporary Access**:
   - Auto-expiring grants
   - Renewable grants
   - Access usage tracking

4. **Admin UI**:
   - Web-based admin panel
   - Visual access management
   - Audit log viewer

---

## API Documentation

Full API documentation available at:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

All admin endpoints are tagged with `admin-*` for easy filtering.
