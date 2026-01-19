# Setup Guide - LLM Chatbot Backend

## Prerequisites

- Python 3.11 or higher
- `uv` package manager (recommended) or `pip`
- API keys for at least one LLM provider (OpenAI, Anthropic, or Google)
- Optional: PostgreSQL for production deployment
- Optional: Ollama running locally for development

## Step-by-Step Setup

### 1. Install Dependencies

```bash
# Navigate to project directory
cd /home/shubh/projects/llm_chatbot_backend

# Create and activate virtual environment
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
uv pip install -e ".[dev]"

# For PostgreSQL support
uv pip install -e ".[postgres,dev]"
```

### 2. Configure Environment Variables

```bash
# Copy the example environment file
cp .env.example .env

# Edit the .env file with your configuration
nano .env
```

**Minimal .env Configuration:**

```bash
# Choose ONE provider and add its API key
OPENAI_API_KEY=sk-...
# OR
ANTHROPIC_API_KEY=sk-ant-...
# OR
GOOGLE_API_KEY=...

# Database (defaults to SQLite if not specified)
DATABASE_URL=sqlite+aiosqlite:///./data/sessions.db

# LLM Configuration
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o
```

**For Production (PostgreSQL):**

```bash
# Database
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/llm_chatbot

# LLM Configuration
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o

# API Keys
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
```

**For Development (Ollama):**

```bash
# Make sure Ollama is running: ollama serve

# Database
DATABASE_URL=sqlite+aiosqlite:///./data/sessions.db

# LLM Configuration
LLM_PROVIDER=ollama
LLM_MODEL=llama3.1:8b

# Ollama Configuration
OLLAMA_BASE_URL=http://localhost:11434
```

### 3. Configure MCP Servers (Optional)

Edit `config/mcp_servers.yaml` to enable MCP servers:

**Example: Enable Tavily Search:**

```yaml
mcp_servers:
  - id: tavily
    name: Tavily Search
    transport: streamable_http
    endpoint: https://api.tavily.com/mcp
    headers:
      Authorization: Bearer ${TAVILY_API_KEY}
    enabled: true  # Set to true to enable
```

Don't forget to add `TAVILY_API_KEY` to your `.env` file:

```bash
TAVILY_API_KEY=tvly-...
```

### 4. Verify Configuration

```bash
# Test that imports work
python -c "from config.settings import get_settings; s = get_settings(); print(f'Provider: {s.get_llm_provider()}, Model: {s.get_llm_model()}')"

# Should output something like:
# Provider: openai, Model: gpt-4o
```

### 5. Start the Application

**Option 1: Using uvicorn (recommended for development)**

```bash
uvicorn llm_chatbot_backend.api.app:app --reload --port 8000
```

**Option 2: Using main.py**

```bash
python main.py
```

The server will start on `http://localhost:8000`

### 6. Verify the Application is Running

Open your browser and navigate to:

- **API Documentation (Swagger UI)**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health
- **Detailed Health Check**: http://localhost:8000/health/detailed

You should see the API documentation and a healthy status.

### 7. Create Your First User and Get an API Key

```bash
# Register a new user
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "email": "test@example.com",
    "password": "securepass123"
  }'

# Save the API key from the response
# Example response:
# {
#   "user_id": "user-abc123",
#   "api_key": "llm_xxxxxxxxxxxxxxxxxxxxxxxxxxxx",
#   "message": "User registered successfully"
# }
```

### 8. Send Your First Chat Message

```bash
# Set your API key
export API_KEY="llm_xxxxxxxxxxxxxxxxxxxxxxxxxxxx"

# Send a chat message
curl -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Hello! How are you?"
  }'

# You should receive a response from the LLM
```

## Common Issues and Solutions

### Issue: "Module not found" errors

**Solution:** Make sure you're in the virtual environment and dependencies are installed:

```bash
source .venv/bin/activate
uv pip install -e ".[dev]"
```

### Issue: "API key not found" error

**Solution:** Check that your `.env` file has the correct API key and the provider matches:

```bash
# Check your .env file
cat .env | grep API_KEY

# Make sure LLM_PROVIDER matches the API key you have
# e.g., if you have OPENAI_API_KEY, set LLM_PROVIDER=openai
```

### Issue: Database connection errors

**Solution:** For SQLite, make sure the `data/` directory exists:

```bash
mkdir -p data
```

For PostgreSQL, make sure:
1. PostgreSQL is running
2. Database exists: `createdb llm_chatbot`
3. Connection string is correct in `.env`

### Issue: MCP server connection fails

**Solution:** MCP server failures don't prevent the app from starting. Check:

1. The MCP server endpoint is correct
2. API keys for MCP servers are in `.env`
3. Set `enabled: false` in `config/mcp_servers.yaml` to disable problematic servers

### Issue: "Cannot import init_chat_model"

**Solution:** Make sure LangChain is properly installed:

```bash
uv pip install langchain langchain-openai langchain-anthropic langchain-google-genai langchain-ollama
```

## Testing with Tavily MCP Server

To test MCP integration with Tavily:

1. Get a Tavily API key from https://tavily.com
2. Add to `.env`: `TAVILY_API_KEY=tvly-...`
3. Enable in `config/mcp_servers.yaml`:
   ```yaml
   - id: tavily
     enabled: true
   ```
4. Restart the application
5. Check MCP tools:
   ```bash
   curl -X GET http://localhost:8000/mcp/tools \
     -H "Authorization: Bearer $API_KEY"
   ```
6. Send a message that will use the tool:
   ```bash
   curl -X POST http://localhost:8000/chat \
     -H "Authorization: Bearer $API_KEY" \
     -H "Content-Type: application/json" \
     -d '{
       "message": "Search the web for recent news about AI"
     }'
   ```

## Production Deployment Checklist

- [ ] Use PostgreSQL instead of SQLite
- [ ] Set strong passwords for database
- [ ] Use environment variables for all secrets
- [ ] Enable HTTPS/TLS
- [ ] Configure CORS properly in `src/api/app.py`
- [ ] Set up proper logging (use file-based logs)
- [ ] Use a process manager (systemd, supervisor, or Docker)
- [ ] Set up monitoring and alerting
- [ ] Configure backups for the database
- [ ] Review and harden security settings
- [ ] Use a reverse proxy (nginx, Caddy)
- [ ] Rate limiting on API endpoints

## Next Steps

1. Explore the API documentation at http://localhost:8000/docs
2. Test different LLM providers by updating `/chat/config`
3. Create custom system prompts via `/prompts/custom`
4. Connect to local MCP servers using stdio transport
5. Build a frontend application using the REST API or WebSocket

## Support

For issues or questions:
- Check the README.md for API documentation
- Review the configuration files in `config/`
- Check application logs in `app.log`
- Review the plan document at `.claude/plans/` for architecture details
