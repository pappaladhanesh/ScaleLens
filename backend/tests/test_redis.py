import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from app.db import redis_client
from app.core.config import get_settings

@pytest.fixture
async def cleanup_redis():
    yield
    await redis_client.close_redis_connection()
    redis_client._state.client = None

@pytest.mark.asyncio
async def test_redis_running(cleanup_redis):
    """Test successful Redis connection and ping."""
    mock_redis = AsyncMock()
    mock_redis.ping.return_value = True
    
    with patch("app.db.redis_client.aioredis.from_url", return_value=mock_redis):
        await redis_client.connect_to_redis()
        
    assert redis_client.get_redis() is not None
    assert await redis_client.ping() is True

@pytest.mark.asyncio
async def test_redis_unavailable(cleanup_redis):
    """Test when Redis is completely down (ping raises Exception)."""
    mock_redis = AsyncMock()
    mock_redis.ping.side_effect = ConnectionRefusedError("Connection refused")
    
    with patch("app.db.redis_client.aioredis.from_url", return_value=mock_redis):
        await redis_client.connect_to_redis()
        
    # State should be cleared so the app can continue gracefully
    assert redis_client.get_redis() is None
    assert await redis_client.ping() is False

@pytest.mark.asyncio
async def test_redis_timeout_fallback(cleanup_redis):
    """Test get() fallback when Redis is timing out."""
    # First connect successfully
    mock_redis = AsyncMock()
    mock_redis.ping.return_value = True
    
    with patch("app.db.redis_client.aioredis.from_url", return_value=mock_redis):
        await redis_client.connect_to_redis()
        
    assert redis_client.get_redis() is not None
    
    # Now simulate a timeout during a GET operation
    mock_redis.get.side_effect = asyncio.TimeoutError("Timeout")
    
    # Should gracefully return None and not crash
    result = await redis_client.get("sl:cache:test_key")
    assert result is None

@pytest.mark.asyncio
async def test_cache_miss_fallback(cleanup_redis):
    """Test get() fallback when cache miss occurs."""
    mock_redis = AsyncMock()
    mock_redis.ping.return_value = True
    mock_redis.get.return_value = None  # Cache miss
    
    with patch("app.db.redis_client.aioredis.from_url", return_value=mock_redis):
        await redis_client.connect_to_redis()
        
    result = await redis_client.get("sl:cache:test_key")
    assert result is None
    
    # Ensure metrics misses was incremented
    mock_redis.incr.assert_called_with("sl:metrics:misses")
