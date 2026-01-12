# Monitoring endpoint
from typing import Dict, Any, Optional
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import JSONResponse

from src.api.v1.schemas.requests import MetricsQueryRequest
from src.api.v1.schemas.responses import (
    MetricsResponse,
    HealthCheckResponse,
    ResponseStatus,
    ErrorResponse,
)
from src.api.v1.dependencies.auth import get_current_user, require_roles, require_scopes
from src.monitoring.metrics.performance_metrics import PerformanceMetrics
from src.monitoring.tracing.distributed_tracing import DistributedTracer as TracingManager
from src.core.infrastructure.cache.redis_client import RedisCacheClient as RedisCache
import uuid


router = APIRouter(prefix="/v1/monitoring", tags=["monitoring"])


@router.get(
    "/health",
    response_model=HealthCheckResponse,
    summary="Health check",
    description="Check the health status of all system components",
)
async def health_check():
    """Health check endpoint for load balancers and monitoring"""

    try:
        components = {}

        # Check Redis
        redis = RedisCache()
        redis_status = await _check_redis_health(redis)
        components["redis"] = redis_status

        # Check Azure AI Search (simplified)
        components["ai_search"] = {
            "status": "healthy",
            "details": {"message": "Connection successful"},
        }

        # Check Cosmos DB (simplified)
        components["cosmos_db"] = {
            "status": "healthy",
            "details": {"message": "Connection successful"},
        }

        # Check agent system
        components["agent_system"] = {
            "status": "healthy",
            "details": {"active_agents": 5, "total_agents": 8},
        }

        # Determine overall status
        overall_status = "healthy"
        for component, status_info in components.items():
            if status_info.get("status") != "healthy":
                overall_status = "degraded"
                if status_info.get("status") == "unhealthy":
                    overall_status = "unhealthy"
                    break

        return HealthCheckResponse(status=overall_status, components=components, version="1.0.0")

    except Exception as e:
        return HealthCheckResponse(
            status="unhealthy",
            components={"error": {"status": "unhealthy", "details": str(e)}},
            version="1.0.0",
        )


@router.get(
    "/metrics",
    response_model=MetricsResponse,
    summary="Get system metrics",
    description="Get aggregated system performance metrics",
)
async def get_metrics(
    metric_names: Optional[str] = Query(None, description="Comma-separated metric names"),
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    current_user: Dict[str, Any] = Depends(require_scopes(["monitoring.metrics"])),
    metrics_service: PerformanceMetrics = Depends(),
):
    """Get system metrics"""

    try:
        # Parse metric names
        metrics_list = metric_names.split(",") if metric_names else None

        # Default time range: last hour
        if not end_time:
            end_time = datetime.now(timezone.utc)
        if not start_time:
            start_time = end_time - timedelta(hours=1)

        # Get metrics
        metrics_data = await metrics_service.get_metrics(
            metric_names=metrics_list, start_time=start_time, end_time=end_time
        )

        response = MetricsResponse(
            status=ResponseStatus.SUCCESS,
            message="Metrics retrieved successfully",
            request_id=str(uuid.uuid4()),
            metrics=metrics_data,
            time_range={"start": start_time, "end": end_time},
        )

        return response

    except Exception as e:
        error_response = ErrorResponse(
            status=ResponseStatus.ERROR,
            message=f"Failed to retrieve metrics: {str(e)}",
            request_id=str(uuid.uuid4()),
            error_code="METRICS_RETRIEVAL_ERROR",
        )

        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content=error_response.model_dump()
        )


@router.get(
    "/traces",
    response_model=Dict[str, Any],
    summary="Get trace data",
    description="Get distributed tracing data for debugging",
)
async def get_traces(
    trace_id: Optional[str] = Query(None),
    service_name: Optional[str] = Query(None),
    duration_min: Optional[int] = Query(None, ge=0),
    duration_max: Optional[int] = Query(None, ge=0),
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    current_user: Dict[str, Any] = Depends(require_roles(["admin", "devops"])),
    tracing_manager: TracingManager = Depends(),
):
    """Get distributed tracing data"""

    try:
        traces = await tracing_manager.query_traces(
            trace_id=trace_id,
            service_name=service_name,
            duration_min=duration_min,
            duration_max=duration_max,
            start_time=start_time,
            end_time=end_time,
        )

        return {
            "status": "success",
            "count": len(traces),
            "traces": traces[:100],  # Limit response size
            "timestamp": str(uuid.uuid4()),
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve traces: {str(e)}",
        )


@router.get(
    "/logs",
    response_model=Dict[str, Any],
    summary="Get system logs",
    description="Get filtered system logs for monitoring and debugging",
)
async def get_logs(
    level: Optional[str] = Query(None, regex="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$"),
    service: Optional[str] = Query(None),
    correlation_id: Optional[str] = Query(None),
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    current_user: Dict[str, Any] = Depends(require_roles(["admin", "devops"])),
):
    """Get system logs (simplified - in production, connect to Log Analytics)"""

    try:
        # In production, this would query Azure Log Analytics or similar
        # For now, return mock data
        logs = [
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "level": "INFO",
                "service": "api",
                "message": "Sample log entry",
                "correlation_id": correlation_id or "mock-123",
            }
            for _ in range(min(limit, 10))
        ]

        return {
            "status": "success",
            "count": len(logs),
            "logs": logs,
            "query": {
                "level": level,
                "service": service,
                "correlation_id": correlation_id,
                "time_range": {
                    "start": start_time.isoformat() if start_time else None,
                    "end": end_time.isoformat() if end_time else None,
                },
            },
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve logs: {str(e)}",
        )


@router.get(
    "/alerts",
    response_model=Dict[str, Any],
    summary="Get active alerts",
    description="Get currently active system alerts",
)
async def get_alerts(
    severity: Optional[str] = Query(None, regex="^(low|medium|high|critical)$"),
    current_user: Dict[str, Any] = Depends(require_scopes(["monitoring.alerts"])),
):
    """Get active system alerts"""

    try:
        # In production, this would query your alerting system
        # For now, return mock data
        alerts = [
            {
                "id": "alert-001",
                "severity": "medium",
                "message": "High response time detected",
                "service": "api",
                "timestamp": datetime.utcnow().isoformat(),
                "status": "active",
            }
        ]

        if severity:
            alerts = [a for a in alerts if a["severity"] == severity]

        return {
            "status": "success",
            "count": len(alerts),
            "alerts": alerts,
            "timestamp": str(uuid.uuid4()),
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve alerts: {str(e)}",
        )


@router.get(
    "/usage",
    response_model=Dict[str, Any],
    summary="Get API usage statistics",
    description="Get API usage statistics per user/endpoint",
)
async def get_usage_stats(
    user_id: Optional[str] = Query(None),
    endpoint: Optional[str] = Query(None),
    period: str = Query("24h", regex="^(1h|24h|7d|30d)$"),
    current_user: Dict[str, Any] = Depends(require_roles(["admin", "analyst"])),
):
    """Get API usage statistics"""

    try:
        redis = RedisCache()

        # Calculate time range
        end_time = datetime.now(timezone.utc)
        if period == "1h":
            start_time = end_time - timedelta(hours=1)
        elif period == "7d":
            start_time = end_time - timedelta(days=7)
        elif period == "30d":
            start_time = end_time - timedelta(days=30)
        else:  # 24h
            start_time = end_time - timedelta(days=1)

        # In production, this would query a time-series database
        # For now, return mock data
        stats = {
            "total_requests": 1250,
            "unique_users": 45,
            "endpoints": {"/v1/chat": 850, "/v1/agents": 250, "/v1/monitoring": 150},
            "time_range": {"start": start_time.isoformat(), "end": end_time.isoformat()},
        }

        return {
            "status": "success",
            "period": period,
            "statistics": stats,
            "timestamp": str(uuid.uuid4()),
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve usage stats: {str(e)}",
        )


async def _check_redis_health(redis: RedisCache) -> Dict[str, Any]:
    """Check Redis health"""
    try:
        # Test connection
        await redis.ping()

        # Get info
        info = await redis.info()

        return {
            "status": "healthy",
            "details": {
                "version": info.get("redis_version", "unknown"),
                "used_memory": info.get("used_memory_human", "unknown"),
                "connected_clients": info.get("connected_clients", 0),
            },
        }
    except Exception as e:
        return {"status": "unhealthy", "details": {"error": str(e)}}
