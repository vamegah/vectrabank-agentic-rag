# Message handlers
"""
Message handlers for processing different types of messages in the system.
"""

from typing import Dict, Any, Callable, Optional
from uuid import UUID
import asyncio
from datetime import datetime, timezone

from domain.value_objects.agent_state import AgentState, AgentStatus
from application.services.agent_orchestration import AgentOrchestrationService


class MessageHandler:
    """Base message handler class"""

    def __init__(self, handler_id: UUID, handler_type: str):
        self.handler_id = handler_id
        self.handler_type = handler_type
        self.is_running = False
        self.message_count = 0
        self.error_count = 0

    async def handle(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Handle a message"""
        raise NotImplementedError


class AgentTaskHandler(MessageHandler):
    """Handler for agent task messages"""

    def __init__(
        self,
        handler_id: UUID,
        agent_orchestration_service: AgentOrchestrationService,
        agent_state_repository,
        max_retries: int = 3,
    ):
        super().__init__(handler_id, "agent_task_handler")
        self.orchestration_service = agent_orchestration_service
        self.agent_state_repo = agent_state_repository
        self.max_retries = max_retries

        # Task processing queue
        self.task_queue = asyncio.Queue()
        self.processing_tasks = set()

    async def start(self, worker_count: int = 3):
        """Start message handler workers"""
        self.is_running = True

        # Start worker tasks
        for i in range(worker_count):
            task = asyncio.create_task(self._worker(f"worker-{i}"))
            self.processing_tasks.add(task)

        print(f"Started {worker_count} worker(s) for AgentTaskHandler")

    async def stop(self):
        """Stop message handler"""
        self.is_running = False

        # Wait for processing tasks to complete
        if self.processing_tasks:
            await asyncio.gather(*self.processing_tasks, return_exceptions=True)
            self.processing_tasks.clear()

        print("Stopped AgentTaskHandler")

    async def handle(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Handle agent task message"""
        self.message_count += 1

        try:
            # Put message in queue for processing
            await self.task_queue.put(message)

            return {
                "status": "accepted",
                "message_id": message.get("message_id"),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            self.error_count += 1
            return {"status": "error", "error": str(e), "timestamp": datetime.now(timezone.utc).isoformat()}

    async def _worker(self, worker_name: str):
        """Worker task for processing messages"""
        while self.is_running:
            try:
                # Get message from queue with timeout
                try:
                    message = await asyncio.wait_for(self.task_queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue

                # Process message
                await self._process_message(message)

                # Mark task as done
                self.task_queue.task_done()

            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Worker {worker_name} error: {e}")
                self.error_count += 1

    async def _process_message(self, message: Dict[str, Any]):
        """Process a single message"""
        task_id = message.get("task_id")
        agent_id = message.get("agent_id")
        conversation_id = message.get("conversation_id")

        print(f"Processing task {task_id} for agent {agent_id}")

        try:
            # Update agent status to processing
            await self.agent_state_repo.update_status(UUID(agent_id), AgentStatus.PROCESSING.value)

            # Get conversation
            # This would typically involve getting conversation from repository
            # and calling orchestration service

            # Simulate processing
            await asyncio.sleep(0.1)  # Simulate work

            # Update agent status back to idle
            await self.agent_state_repo.update_status(UUID(agent_id), AgentStatus.IDLE.value)

            print(f"Completed task {task_id}")

        except Exception as e:
            print(f"Error processing task {task_id}: {e}")
            self.error_count += 1

            # Update agent status to error
            try:
                await self.agent_state_repo.update_status(UUID(agent_id), AgentStatus.ERROR.value)
            except Exception:
                pass


class StatusUpdateHandler(MessageHandler):
    """Handler for status update messages"""

    def __init__(self, handler_id: UUID, state_manager):
        super().__init__(handler_id, "status_update_handler")
        self.state_manager = state_manager

    async def handle(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Handle status update message"""
        self.message_count += 1

        try:
            message_type = message.get("type")

            if message_type == "agent_status":
                await self._handle_agent_status(message)
            elif message_type == "conversation_status":
                await self._handle_conversation_status(message)
            elif message_type == "system_health":
                await self._handle_system_health(message)
            else:
                raise ValueError(f"Unknown message type: {message_type}")

            return {
                "status": "processed",
                "message_type": message_type,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            self.error_count += 1
            return {"status": "error", "error": str(e), "timestamp": datetime.now(timezone.utc).isoformat()}

    async def _handle_agent_status(self, message: Dict[str, Any]):
        """Handle agent status update"""
        agent_id = UUID(message["agent_id"])
        new_status = message["status"]

        await self.state_manager.update_agent_status(
            agent_id, new_status, UUID(message.get("task_id")) if message.get("task_id") else None
        )

    async def _handle_conversation_status(self, message: Dict[str, Any]):
        """Handle conversation status update"""
        conversation_id = UUID(message["conversation_id"])
        new_status = message["status"]

        # Update conversation status in repository
        # This would typically involve getting the conversation repository
        pass

    async def _handle_system_health(self, message: Dict[str, Any]):
        """Handle system health update"""
        # Update system health metrics
        pass


class ErrorHandler(MessageHandler):
    """Handler for error messages"""

    def __init__(self, handler_id: UUID, error_logger, alert_system):
        super().__init__(handler_id, "error_handler")
        self.error_logger = error_logger
        self.alert_system = alert_system
        self.error_patterns = {}  # Pattern-based error classification

    async def handle(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Handle error message"""
        self.message_count += 1

        try:
            error_details = message.get("error", {})

            # Classify error
            error_type = self._classify_error(error_details)
            severity = self._determine_severity(error_details)

            # Log error
            await self.error_logger.log_error(
                {
                    "error_type": error_type,
                    "severity": severity,
                    "details": error_details,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "source": message.get("source", "unknown"),
                }
            )

            # Send alert if necessary
            if severity in ["high", "critical"]:
                await self._send_alert(error_type, severity, error_details)

            # Attempt recovery if possible
            recovery_result = await self._attempt_recovery(error_type, error_details)

            return {
                "status": "handled",
                "error_type": error_type,
                "severity": severity,
                "recovery_attempted": recovery_result is not None,
                "recovery_successful": (
                    recovery_result.get("success", False) if recovery_result else False
                ),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            self.error_count += 1
            print(f"Error in error handler: {e}")
            return {"status": "failed", "error": str(e), "timestamp": datetime.now(timezone.utc).isoformat()}

    def _classify_error(self, error_details: Dict[str, Any]) -> str:
        """Classify error based on patterns"""
        error_message = str(error_details.get("message", "")).lower()

        if "timeout" in error_message:
            return "timeout_error"
        elif "connection" in error_message:
            return "connection_error"
        elif "authentication" in error_message:
            return "auth_error"
        elif "validation" in error_message:
            return "validation_error"
        elif "resource" in error_message or "memory" in error_message:
            return "resource_error"
        else:
            return "unknown_error"

    def _determine_severity(self, error_details: Dict[str, Any]) -> str:
        """Determine error severity"""
        error_type = self._classify_error(error_details)

        severity_map = {
            "auth_error": "high",
            "resource_error": "high",
            "connection_error": "medium",
            "timeout_error": "medium",
            "validation_error": "low",
            "unknown_error": "medium",
        }

        return severity_map.get(error_type, "medium")

    async def _send_alert(self, error_type: str, severity: str, details: Dict[str, Any]):
        """Send alert for critical errors"""
        alert_message = {
            "type": "error_alert",
            "error_type": error_type,
            "severity": severity,
            "details": details,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        await self.alert_system.send_alert(alert_message)

    async def _attempt_recovery(
        self, error_type: str, details: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Attempt to recover from error"""
        recovery_strategies = {
            "connection_error": self._recover_connection,
            "timeout_error": self._recover_timeout,
            "resource_error": self._recover_resource,
        }

        recovery_func = recovery_strategies.get(error_type)
        if recovery_func:
            return await recovery_func(details)

        return None

    async def _recover_connection(self, details: Dict[str, Any]) -> Dict[str, Any]:
        """Recovery strategy for connection errors"""
        try:
            # Attempt reconnection logic
            # This would be specific to the connection type
            return {"success": True, "strategy": "reconnection"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _recover_timeout(self, details: Dict[str, Any]) -> Dict[str, Any]:
        """Recovery strategy for timeout errors"""
        try:
            # Implement retry with exponential backoff
            max_retries = details.get("max_retries", 3)
            # ... retry logic ...
            return {"success": True, "strategy": "retry"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _recover_resource(self, details: Dict[str, Any]) -> Dict[str, Any]:
        """Recovery strategy for resource errors"""
        try:
            # Implement resource cleanup or scaling
            return {"success": True, "strategy": "resource_cleanup"}
        except Exception as e:
            return {"success": False, "error": str(e)}


class MessageHandlerFactory:
    """Factory for creating message handlers"""

    @staticmethod
    def create_handler(
        handler_type: str, handler_id: UUID, dependencies: Dict[str, Any]
    ) -> MessageHandler:
        """Create a message handler based on type"""

        if handler_type == "agent_task":
            return AgentTaskHandler(
                handler_id=handler_id,
                agent_orchestration_service=dependencies.get("orchestration_service"),
                agent_state_repository=dependencies.get("agent_state_repo"),
            )

        elif handler_type == "status_update":
            return StatusUpdateHandler(
                handler_id=handler_id, state_manager=dependencies.get("state_manager")
            )

        elif handler_type == "error":
            return ErrorHandler(
                handler_id=handler_id,
                error_logger=dependencies.get("error_logger"),
                alert_system=dependencies.get("alert_system"),
            )

        else:
            raise ValueError(f"Unknown handler type: {handler_type}")
