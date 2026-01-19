# LLM Chatbot Backend with MCP Support

Production-ready FastAPI chatbot backend with native Model Context Protocol (MCP) support and comprehensive admin system.

## 🌟 Features

- 🤖 **Multi-Provider LLM Support**: OpenAI, Anthropic, Google, Ollama
- 🔌 **MCP Integration**: Connect to multiple MCP servers with stdio, SSE, and HTTP transports
- 👥 **Admin System**: Complete user management with role-based access control
- 🔐 **API Key Authentication**: Secure authentication with multiple API keys per user
- 🛡️ **MCP Access Control**: User-level and group-level permissions for MCP servers (public/restricted)
- 👨‍👩‍👧‍👦 **Group Management**: Organize users into groups for simplified access control
- 🚦 **Rate Limiting**: Protect against abuse with per-user and global rate limits
- 💰 **Cost-Based Throttling**: Daily/monthly spending limits per user with automatic blocking
- 💾 **Dual Database Support**: SQLite (dev) and PostgreSQL (production)
- 🧠 **Smart Context Management**: Automatic context compression with progressive summarization
- 🔄 **Runtime Model Switching**: Change LLM provider/model on the fly
- 📊 **Token Tracking & Cost Calculation**: Track usage and estimate costs
- 📈 **Analytics Dashboard**: Comprehensive usage analytics with trends and insights
- 🚀 **WebSocket Streaming**: Real-time token streaming
- 🎯 **Custom System Prompts**: Per-user prompt management
- 📝 **Audit Logging**: Complete audit trail for all admin actions

## 📚 Documentation

- **[SETUP.md](SETUP.md)** - Detailed setup and installation guide
- **[ADMIN_SYSTEM.md](ADMIN_SYSTEM.md)** - Complete admin system documentation
- **[IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)** - Technical implementation details

## 🚀 Quick Start

### 1. Installation

```bash
# Clone and navigate
cd llm_chatbot_backend

# Create virtual environment
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
uv pip install -e ".[dev]"

# For PostgreSQL support
uv pip install -e ".[postgres,dev]"
```

### 2. Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit with your API keys
nano .env
```

**Minimal Configuration:**

```bash
# LLM API Keys (at least one required)
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
GOOGLE_API_KEY=...

# Optional: MCP Server API Keys
TAVILY_API_KEY=tvly-...

# Database (defaults to SQLite)
DATABASE_URL=sqlite+aiosqlite:///./data/sessions.db

# App Settings
LLM_PROVIDER=anthropic
LLM_MODEL=claude-sonnet-4-5-20250929
API_PORT=8000
LOG_LEVEL=INFO
```

### 3. Run the Server

```bash
# Method 1: Using main.py
python main.py

# Method 2: Using uvicorn directly
uvicorn llm_chatbot_backend.api.app:app --reload --port 8000

# Access:
# - API Docs: http://localhost:8000/docs
# - Health: http://localhost:8000/health
```

### 4. Create First Admin User

```bash
# Register a user first via API
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "username": "admin",
    "email": "admin@example.com",
    "password": "securepass123"
  }'

# Grant admin privileges (requires server access)
python admin_cli.py grant-admin \
  --username admin@example.com \
  --reason "Initial admin setup" \
  --confirm
```

## 📖 API Overview

### Public Endpoints

- `POST /auth/register` - User registration
- `POST /auth/login` - User login
- `GET /health` - Health check

### User Endpoints (API Key Required)

**Chat:**
- `POST /chat` - Send message
- `PUT /chat/config` - Update LLM provider/model
- `GET /chat/config` - Get current configuration

**Sessions:**
- `GET /sessions` - List sessions
- `GET /sessions/{id}` - Get session details
- `DELETE /sessions/{id}` - Delete session

**Prompts:**
- `GET /prompts/system` - List system prompts
- `GET /prompts/custom` - List custom prompts
- `POST /prompts/custom` - Create custom prompt
- `PUT /prompts/custom/{id}` - Update custom prompt
- `DELETE /prompts/custom/{id}` - Delete custom prompt

**MCP Servers (Access-Controlled):**
- `GET /mcp/servers` - List accessible servers
- `GET /mcp/tools` - List available tools
- `POST /mcp/servers/{id}/connect` - Connect to server
- `POST /mcp/servers/{id}/disconnect` - Disconnect from server
- `POST /mcp/servers/{id}/reconnect` - Reconnect to server

**API Keys:**
- `GET /auth/api-keys` - List API keys
- `POST /auth/api-keys` - Create new API key
- `DELETE /auth/api-keys/{name}` - Delete API key by name

**Account:**
- `GET /auth/me` - Get current user info
- `DELETE /auth/account` - Delete account

### Admin Endpoints (Admin Role Required)

**MCP Access Management:**
- `POST /admin/mcp/grant` - Grant server access to user
- `DELETE /admin/mcp/revoke` - Revoke server access
- `GET /admin/mcp/access/users/{user_id}` - List user's servers
- `GET /admin/mcp/access/servers/{server_id}` - List server's users
- `GET /admin/mcp/access/all` - List all grants

**User Management:**
- `GET /admin/users` - List all users
- `GET /admin/users/{user_id}` - Get user by ID
- `GET /admin/users/by-username/{username}` - Get user by username
- `PUT /admin/users/{user_id}/activate` - Activate user
- `PUT /admin/users/{user_id}/deactivate` - Deactivate user

**Group Management:**
- `POST /admin/groups` - Create a new group
- `GET /admin/groups` - List all groups
- `GET /admin/groups/{group_id}` - Get group details
- `PUT /admin/groups/{group_id}` - Update group
- `DELETE /admin/groups/{group_id}` - Delete group
- `POST /admin/groups/{group_id}/members` - Add user to group
- `DELETE /admin/groups/{group_id}/members/{user_id}` - Remove user from group
- `GET /admin/groups/{group_id}/members` - List group members
- `POST /admin/groups/{group_id}/servers` - Grant MCP server access to group
- `DELETE /admin/groups/{group_id}/servers/{server_id}` - Revoke group server access
- `GET /admin/groups/{group_id}/servers` - List group's accessible servers

**Audit Logs:**
- `GET /admin/audit/admin-actions` - View admin actions
- `GET /admin/audit/mcp-access` - View MCP access logs
- `GET /admin/audit/system` - View system logs

### WebSocket

- `/ws/chat?api_key=llm_xxx...` - Real-time streaming

## 💡 Usage Examples

### 1. User Registration & Authentication

```bash
# Register
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "username": "john",
    "email": "john@example.com",
    "password": "securepass123"
  }'

# Response:
# {
#   "user_id": "user-abc123",
#   "api_key": "llm_xxxxxxxxxxxxxxxxxxxxxxxxxxxx",
#   "message": "User registered successfully"
# }

# Save your API key
export API_KEY="llm_xxxxxxxxxxxxxxxxxxxxxxxxxxxx"
```

### 2. Send Chat Message

```bash
curl -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What is the capital of France?",
    "provider": "anthropic",
    "model": "claude-sonnet-4-5-20250929"
  }'
```

### 3. Admin: Grant MCP Server Access

```bash
# Admin grants postgres server access to developer
curl -X POST http://localhost:8000/admin/mcp/grant \
  -H "Authorization: Bearer $ADMIN_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "developer@example.com",
    "server_id": "postgres",
    "reason": "Analytics project access",
    "expires_at": "2025-12-31T23:59:59Z"
  }'
```

### 4. List Accessible MCP Servers

```bash
# User sees only servers they have access to
curl -X GET http://localhost:8000/mcp/servers \
  -H "Authorization: Bearer $API_KEY"

# Response shows:
# - Public servers (everyone can access)
# - Restricted servers with explicit grants
# - All servers if user is admin
```

### 5. WebSocket Streaming

```python
import asyncio
import websockets
import json

async def chat_stream():
    uri = f"ws://localhost:8000/ws/chat?api_key={API_KEY}"

    async with websockets.connect(uri) as websocket:
        await websocket.send(json.dumps({
            "message": "Tell me a story",
            "provider": "anthropic",
            "model": "claude-sonnet-4-5-20250929"
        }))

        async for message in websocket:
            data = json.loads(message)
            if data["type"] == "token":
                print(data["content"], end="", flush=True)
            elif data["type"] == "complete":
                print(f"\n\nTokens: {data['token_usage']}")
                break

asyncio.run(chat_stream())
```

## 🔧 Admin Console Commands

### Admin Role Management

```bash
# Grant admin role
python admin_cli.py grant-admin \
  --username admin@example.com \
  --reason "Initial admin setup" \
  --confirm

# Revoke admin role
python admin_cli.py revoke-admin \
  --username user@example.com \
  --reason "Left organization" \
  --confirm

# List all admins
python admin_cli.py list-admins

# View audit logs
python admin_cli.py audit-log --limit 50
python admin_cli.py audit-log --source file
python admin_cli.py audit-log --action GRANT_ADMIN

# Create database tables
python admin_cli.py db-migrate
```

### Group Management

```bash
# Create a group
python admin_cli.py create-group \
  --name "Engineering" \
  --description "Engineering team" \
  --admin admin@example.com

# List all groups
python admin_cli.py list-groups

# Add user to group
python admin_cli.py add-member \
  --group-id group-xxx \
  --username developer@example.com \
  --admin admin@example.com

# Remove user from group
python admin_cli.py remove-member \
  --group-id group-xxx \
  --username developer@example.com

# List group members
python admin_cli.py list-group-members \
  --group-id group-xxx

# Grant MCP server access to group
python admin_cli.py grant-group-access \
  --group-id group-xxx \
  --server-id postgres \
  --reason "Engineering needs database access" \
  --admin admin@example.com

# Revoke group server access
python admin_cli.py revoke-group-access \
  --group-id group-xxx \
  --server-id postgres
```

## 🏗️ Project Structure

```
llm_chatbot_backend/
├── admin_cli.py                         # Admin console app
├── main.py                              # Application entry point
├── config/                              # YAML configurations
│   ├── settings.py                      # Settings loader
│   ├── mcp_servers.yaml                 # MCP server definitions
│   ├── llm_config.yaml                  # LLM provider configs
│   ├── chat_config.yaml                 # Chat settings
│   └── system_prompts.yaml              # Prompt templates
├── llm_chatbot_backend/
│   ├── admin/                           # Admin management
│   │   ├── admin_manager.py             # Role operations
│   │   └── audit_logger.py              # Audit logging
│   ├── core/                            # Core models
│   │   ├── enums/                       # Enumerations
│   │   ├── exceptions/                  # Custom exceptions
│   │   └── models/                      # Pydantic & SQLAlchemy models
│   ├── mcp/                             # MCP layer
│   │   ├── transports/                  # Transport implementations
│   │   ├── connection_manager.py        # Multi-server orchestrator
│   │   ├── server_client.py             # Server client
│   │   └── tool_adapter.py              # MCP → LangChain adapter
│   ├── chat/                            # Chat layer
│   │   ├── storage/                     # Database operations
│   │   ├── context/                     # Context management
│   │   ├── llm/                         # Model factory
│   │   ├── agents/                      # Agent factory
│   │   ├── prompts/                     # Prompt manager
│   │   ├── streaming/                   # Stream handler
│   │   └── chat_service.py              # Main orchestrator
│   └── api/                             # API layer
│       ├── app.py                       # FastAPI app
│       ├── auth/                        # Authentication
│       ├── dependencies/                # FastAPI dependencies
│       ├── routes/                      # API routes
│       │   ├── admin/                   # Admin endpoints
│       │   ├── auth.py
│       │   ├── chat.py
│       │   ├── sessions.py
│       │   ├── prompts.py
│       │   ├── mcp.py
│       │   └── health.py
│       └── websocket/                   # WebSocket endpoint
├── logs/                                # Audit logs
│   └── admin_audit.log                  # Admin action logs
└── data/                                # Runtime data
    └── sessions.db                      # SQLite database
```

## 🔒 MCP Access Control

### Access Levels (Configured in `mcp_servers.yaml`)

```yaml
servers:
  # Public server - all users can access
  - id: "tavily"
    name: "Tavily Web Search"
    access_level: "public"
    enabled: true

  # Restricted server - explicit grants only
  - id: "postgres"
    name: "PostgreSQL Database"
    access_level: "restricted"
    enabled: false
```

### Access Resolution Priority

1. **Admin Users** → Can access ALL servers (override)
2. **User Direct Grants** → Explicit user-level access to restricted servers
3. **Group Grants** → Access via group membership
4. **Public Servers** → Default access for all authenticated users

### Access Patterns

**Public Servers:**
- All authenticated users can access
- No explicit grants needed
- Example: Tavily web search

**Restricted Servers (User-Level):**
- Admin grants access to individual users
- User can access until grant expires or is revoked
- Example: Grant database access to specific developer

**Restricted Servers (Group-Level):**
- Admin creates a group (e.g., "Engineering", "ML Team")
- Admin adds users to the group
- Admin grants MCP server access to the entire group
- All group members inherit server access
- **Benefits**: Manage 100 users with 5 groups instead of 100 individual grants

### Group-Based Access Example

```bash
# 1. Create group
POST /admin/groups
{"name": "Engineering", "description": "Engineering team"}

# 2. Add users to group
POST /admin/groups/group-123/members
{"username": "dev1@example.com"}

POST /admin/groups/group-123/members
{"username": "dev2@example.com"}

# 3. Grant server access to entire group
POST /admin/groups/group-123/servers
{"server_id": "postgres", "reason": "Engineering needs database access"}

# Result: Both dev1 and dev2 can now access postgres server
# Adding more engineers? Just add them to the group - they inherit access automatically
```

## 🧪 Development

```bash
# Run tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=llm_chatbot_backend --cov-report=html

# Format code
black llm_chatbot_backend tests

# Lint
ruff check llm_chatbot_backend tests

# Type check
mypy llm_chatbot_backend
```

## 🗄️ Database

### SQLite (Default - Development)

```bash
DATABASE_URL=sqlite+aiosqlite:///./data/sessions.db
```

### PostgreSQL (Production)

```bash
DATABASE_URL=postgresql+asyncpg://user:pass@localhost/dbname
```

### Schema

**Core Tables:**
- **users** - User accounts with admin flag
- **api_keys** - API key management
- **sessions** - Chat sessions
- **messages** - Conversation history
- **custom_prompts** - User-created prompts

**Access Control Tables:**
- **user_groups** - Group definitions
- **group_members** - User membership in groups
- **mcp_server_access** - User-level MCP server access grants
- **group_mcp_access** - Group-level MCP server access grants

**Audit Tables:**
- **admin_audit_log** - Admin action logs (API)
- **system_audit_log** - System operation logs (console)

## 📝 Configuration Files

All configuration in YAML with environment variable substitution:

- `config/mcp_servers.yaml` - MCP server definitions with access levels
- `config/llm_config.yaml` - LLM providers, models, and pricing
- `config/chat_config.yaml` - Chat and context settings
- `config/system_prompts.yaml` - System prompt templates
- `config/rate_limits.yaml` - Rate limiting and cost throttling configuration

## 🚦 Rate Limiting & Cost Control

### Rate Limiting Strategy

**Multi-Tiered Protection:**
- **Per-User Limits**: Prevent individual users from spamming
- **Global Limits**: Protect overall system capacity
- **Endpoint-Specific Limits**: Different limits for expensive vs cheap operations
- **Cost-Based Throttling**: Daily/monthly spending limits per user

### Default Limits

**Standard Users:**
- 60 requests/minute (1/sec average)
- 1,000 requests/hour
- 10,000 requests/day

**Admin Users:**
- 120 requests/minute (2/sec average)
- 5,000 requests/hour
- 50,000 requests/day

**Critical Endpoints:**
- `/auth/register`: 5/minute (prevent mass account creation)
- `/auth/login`: 10/minute (prevent brute force)
- `/chat`: 30/minute (expensive LLM calls)
- `/ws/chat`: 10/minute (WebSocket connections and messages)

### Cost-Based Throttling

**Per-User Limits:**
- Daily: $10/day
- Monthly: $200/month

**Global Limits:**
- Daily: $500/day (system-wide)

**Behavior:**
- **At 80%**: Warning logged
- **At 100%**: Requests blocked with 429 status code
- **Headers**: X-RateLimit-* headers included in responses

### WebSocket Rate Limiting

WebSocket connections and messages are rate-limited independently to prevent abuse:

**Connection-Level Limiting:**
- Rate limit checked before accepting WebSocket connection
- Rejected connections receive close code `1008` with retry-after message
- Default: 10 connections/minute per user

**Message-Level Limiting:**
- Each message sent through WebSocket is rate-limited
- Rate-limited messages receive error response with retry-after time
- Connection stays open but message is rejected
- Default: 10 messages/minute per user (shared with connection limit)

**Example Error Response:**
```json
{
  "type": "error",
  "error": "Rate limit exceeded. Please wait 42 seconds.",
  "retry_after": 42
}
```

**Implementation Details:**
- Uses diskcache for persistent, isolated storage
- Sliding window algorithm for accurate rate limiting
- Per-user tracking with automatic cleanup
- No shared state between applications on same server

### Storage Backends

**Production (Default - Recommended):** 🎯
```yaml
storage:
  backend: disk  # Diskcache - persistent, isolated, no external service!
  disk:
    directory: ./data/rate_limit_cache
    size_limit: 104857600  # 100 MB
```

**Advantages of Diskcache:**
- ✅ **No external service** - Self-contained in your project
- ✅ **Isolated** - Private to your application (no shared resources)
- ✅ **Persistent** - Survives server restarts
- ✅ **Good concurrency** - Handles multiple requests efficiently
- ✅ **Low RAM usage** - Uses disk with smart caching
- ✅ **Zero configuration** - Works out of the box

**Alternative (In-Memory):**
```yaml
storage:
  backend: memory  # Fast but non-persistent, resets on restart
```

### Configuration

Edit `config/rate_limits.yaml` to customize limits:

```yaml
per_user:
  default:
    requests_per_minute: 60
    requests_per_hour: 1000
    requests_per_day: 10000

cost_limits:
  enabled: true
  per_user_daily: 10.0    # $10/day
  per_user_monthly: 200.0  # $200/month
  action: "block"          # or "warn"
```

### Environment Variables

```bash
# Rate limit storage backend
RATE_LIMIT_STORAGE=disk  # or "memory"

# Diskcache directory (optional, has default)
RATE_LIMIT_CACHE_DIR=./data/rate_limit_cache
```

## 🔐 Security Features

- **Password Hashing**: Bcrypt with salt
- **API Key Hashing**: SHA-256 for fast lookups
- **Access Control**: User-level AND group-level MCP server permissions
- **Group Management**: Organize users for simplified access control
- **Rate Limiting**: Per-user, global, and endpoint-specific limits
- **Cost Throttling**: Automatic blocking at daily/monthly spending limits
- **Audit Logging**: All admin actions logged (file + database)
- **Physical Security**: Admin role grants require server access
- **Cascade Deletes**: Automatic cleanup of user data
- **Expiring Grants**: Optional expiration on access grants

## 📊 Monitoring

- **Health Endpoint**: `/health` for basic health check
- **Server Status**: `/mcp/servers` for MCP server health
- **Audit Logs**: File and database logs for compliance
- **Token Tracking**: Per-message and per-session usage tracking
- **Cost Estimation**: Real-time cost calculation

### Analytics Dashboard

The system provides comprehensive usage analytics through dedicated API endpoints.

**User Analytics** (Any authenticated user):

```bash
# Get your own usage stats for last 30 days
curl http://localhost:8000/analytics/my-usage \
  -H "Authorization: Bearer $API_KEY"

# Customize time period (7, 30, 90, 365 days)
curl "http://localhost:8000/analytics/my-usage?days=7" \
  -H "Authorization: Bearer $API_KEY"
```

**System-Wide Analytics** (Admin only):

```bash
# System overview - total users, sessions, costs
curl "http://localhost:8000/analytics/system?days=30" \
  -H "Authorization: Bearer $ADMIN_API_KEY"

# Daily usage trends - daily breakdown
curl "http://localhost:8000/analytics/trends/daily?days=30" \
  -H "Authorization: Bearer $ADMIN_API_KEY"

# Top users by messages, tokens, and cost
curl "http://localhost:8000/analytics/top-users?limit=10&days=30" \
  -H "Authorization: Bearer $ADMIN_API_KEY"

# Individual user stats (admin view)
curl "http://localhost:8000/analytics/user/user-abc123?days=30" \
  -H "Authorization: Bearer $ADMIN_API_KEY"
```

**Analytics Metrics**:

- **Usage Stats**: Total sessions, messages, active users
- **Token Tracking**: Prompt tokens, completion tokens, total tokens
- **Cost Analysis**: Estimated costs based on provider pricing
- **Trends**: Daily/weekly/monthly usage patterns
- **Top Users**: Identify high-usage accounts
- **Time Periods**: Flexible date ranges (1-365 days)

**Use Cases**:

1. **Personal Usage**: Track your own API consumption and costs
2. **System Health**: Monitor overall platform usage and growth
3. **Capacity Planning**: Identify usage trends for scaling decisions
4. **Cost Management**: Track spending and identify cost optimization opportunities
5. **User Insights**: Understand power users and usage patterns

**Python Example**:

```python
import httpx

async def get_analytics():
    async with httpx.AsyncClient() as client:
        # Get my usage
        response = await client.get(
            "http://localhost:8000/analytics/my-usage",
            headers={"Authorization": f"Bearer {api_key}"},
            params={"days": 30}
        )
        data = response.json()

        print(f"Total Sessions: {data['total_sessions']}")
        print(f"Total Messages: {data['total_messages']}")
        print(f"Total Tokens: {data['token_usage']['total_tokens']}")
        print(f"Total Cost: ${data['cost_stats']['total_cost']:.4f}")
```

## 🚨 Troubleshooting

### Server Won't Start

```bash
# Check database
python -c "from llm_chatbot_backend.chat.storage.database import get_database; import asyncio; asyncio.run(get_database().create_tables())"

# Check MCP connections
curl http://localhost:8000/mcp/servers -H "Authorization: Bearer $API_KEY"
```

### User Can't Access MCP Server

```bash
# Admin grants access
curl -X POST http://localhost:8000/admin/mcp/grant \
  -H "Authorization: Bearer $ADMIN_API_KEY" \
  -d '{"username":"user@example.com","server_id":"postgres","reason":"Grant access"}'
```

### View Audit Logs

```bash
# Console logs
python admin_cli.py audit-log --limit 50

# Database logs
curl http://localhost:8000/admin/audit/system \
  -H "Authorization: Bearer $ADMIN_API_KEY"
```

## 📚 Additional Resources

- **[SETUP.md](SETUP.md)** - Complete setup guide with troubleshooting
- **[ADMIN_SYSTEM.md](ADMIN_SYSTEM.md)** - Admin system documentation
- **[IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)** - Technical details
- **API Docs**: http://localhost:8000/docs (Swagger UI)
- **ReDoc**: http://localhost:8000/redoc

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## 📄 License

MIT License - See LICENSE file for details

## 🎯 Roadmap

- [ ] Role-Based Access Control (RBAC) for organizations
- [ ] Access request workflow with approvals
- [ ] Web-based admin panel
- [ ] Advanced analytics dashboard
- [ ] Rate limiting and caching
- [ ] Alembic database migrations
- [ ] Comprehensive test suite
- [ ] CI/CD pipeline

---

**Status**: Production Ready ✅

Built with FastAPI, LangChain, LangGraph, and MCP SDK.
