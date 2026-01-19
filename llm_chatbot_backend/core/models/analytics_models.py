"""Analytics response models for usage statistics."""
from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class TokenUsageStats(BaseModel):
    """Token usage statistics."""
    total_tokens: int = Field(description="Total tokens used")
    prompt_tokens: int = Field(description="Prompt tokens used")
    completion_tokens: int = Field(description="Completion tokens used")


class CostStats(BaseModel):
    """Cost statistics."""
    total_cost: float = Field(description="Total cost in USD")
    prompt_cost: float = Field(description="Prompt cost in USD")
    completion_cost: float = Field(description="Completion cost in USD")


class UserUsageStats(BaseModel):
    """User-specific usage statistics."""
    user_id: str
    username: str

    # Session stats
    total_sessions: int = Field(description="Total number of sessions")
    active_sessions: int = Field(description="Number of active sessions")

    # Message stats
    total_messages: int = Field(description="Total messages sent")

    # Token and cost stats
    token_usage: TokenUsageStats
    cost_stats: CostStats

    # Time range
    period_start: datetime
    period_end: datetime


class SystemUsageStats(BaseModel):
    """System-wide usage statistics."""

    # User stats
    total_users: int = Field(description="Total registered users")
    active_users: int = Field(description="Active users in period")

    # Session stats
    total_sessions: int = Field(description="Total sessions")
    active_sessions: int = Field(description="Active sessions")

    # Message stats
    total_messages: int = Field(description="Total messages")

    # Token and cost stats
    token_usage: TokenUsageStats
    cost_stats: CostStats

    # Time range
    period_start: datetime
    period_end: datetime


class MCPToolUsageStats(BaseModel):
    """MCP tool usage statistics."""
    server_id: str
    tool_name: str
    total_calls: int = Field(description="Total number of calls")
    successful_calls: int = Field(description="Successful calls")
    failed_calls: int = Field(description="Failed calls")
    avg_execution_time_ms: Optional[float] = Field(
        None, description="Average execution time in milliseconds"
    )
    last_used: Optional[datetime] = Field(None, description="Last time the tool was used")


class MCPServerUsageStats(BaseModel):
    """MCP server usage statistics."""
    server_id: str
    server_name: str
    total_tool_calls: int = Field(description="Total tool calls to this server")
    unique_tools_used: int = Field(description="Number of unique tools used")
    top_tools: List[MCPToolUsageStats] = Field(
        description="Most used tools on this server"
    )
    period_start: datetime
    period_end: datetime


class DailyUsageStats(BaseModel):
    """Daily usage statistics."""
    date: datetime = Field(description="Date (midnight UTC)")
    total_messages: int
    total_sessions: int
    unique_users: int
    token_usage: TokenUsageStats
    cost_stats: CostStats


class UsageTrendStats(BaseModel):
    """Usage trend statistics over time."""
    daily_stats: List[DailyUsageStats] = Field(
        description="Daily statistics for the period"
    )
    period_start: datetime
    period_end: datetime


class TopUsersStats(BaseModel):
    """Top users by usage."""
    top_by_messages: List[UserUsageStats] = Field(
        description="Top users by message count"
    )
    top_by_tokens: List[UserUsageStats] = Field(
        description="Top users by token usage"
    )
    top_by_cost: List[UserUsageStats] = Field(
        description="Top users by cost"
    )
    period_start: datetime
    period_end: datetime


class AnalyticsOverview(BaseModel):
    """Complete analytics overview."""
    system_stats: SystemUsageStats
    mcp_stats: List[MCPServerUsageStats]
    recent_trends: UsageTrendStats
    top_users: TopUsersStats
