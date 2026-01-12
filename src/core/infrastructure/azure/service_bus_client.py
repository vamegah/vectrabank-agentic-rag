# Azure Service Bus client
"""
Azure Service Bus client for message brokering between agents.
"""

import asyncio
from typing import Dict, Optional, Any, Callable
from uuid import UUID
import json
from datetime import datetime, timezone

from azure.servicebus import ServiceBusClient, ServiceBusMessage
from azure.servicebus.aio import ServiceBusClient as AsyncServiceBusClient
from azure.servicebus.aio.management import ServiceBusAdministrationClient

from ...application.ports import MessageBroker


class AzureServiceBusClient(MessageBroker):
    """
    Azure Service Bus implementation of MessageBroker interface.
    Provides reliable messaging between agents.
    """

    def __init__(
        self,
        connection_string: str,
        namespace: Optional[str] = None,
        credential: Optional[Any] = None,
    ):
        self.connection_string = connection_string
        self.namespace = namespace
        self.credential = credential

        # Initialize clients
        self.client = None
        self.admin_client = None
        self._initialize_clients()

        # Subscription tracking
        self.subscriptions: Dict[str, Dict] = {}
        self.message_handlers: Dict[str, Callable] = {}

        # Response tracking for request-response pattern
        self.pending_responses: Dict[str, asyncio.Future] = {}

    def _initialize_clients(self):
        """Initialize Service Bus clients"""
        try:
            if self.connection_string:
                self.client = AsyncServiceBusClient.from_connection_string(
                    conn_str=self.connection_string
                )
                self.admin_client = ServiceBusAdministrationClient.from_connection_string(
                    conn_str=self.connection_string
                )
            elif self.namespace and self.credential:
                self.client = AsyncServiceBusClient(
                    fully_qualified_namespace=self.namespace, credential=self.credential
                )
                self.admin_client = ServiceBusAdministrationClient(
                    fully_qualified_namespace=self.namespace, credential=self.credential
                )
            else:
                raise ValueError(
                    "Either connection_string or namespace+credential must be provided"
                )

            print("Initialized Azure Service Bus client")

        except Exception as e:
            print(f"Error initializing Service Bus client: {e}")
            raise

    async def create_topic_if_not_exists(self, topic_name: str):
        """Create topic if it doesn't exist"""
        try:
            await self.admin_client.create_topic(topic_name)
            print(f"Created topic: {topic_name}")
        except Exception as e:
            # Topic might already exist
            if "already exists" not in str(e):
                print(f"Error creating topic {topic_name}: {e}")

    async def create_subscription_if_not_exists(
        self, topic_name: str, subscription_name: str, rule_name: str = "$Default"
    ):
        """Create subscription if it doesn't exist"""
        try:
            await self.admin_client.create_subscription(
                topic_name, subscription_name, default_rule_name=rule_name
            )
            print(f"Created subscription {subscription_name} on topic {topic_name}")
        except Exception as e:
            # Subscription might already exist
            if "already exists" not in str(e):
                print(f"Error creating subscription: {e}")

    async def publish(self, topic: str, message: Dict[str, Any]) -> bool:
        """
        Publish a message to a topic.

        Args:
            topic: Topic name
            message: Message dictionary

        Returns:
            True if successful
        """
        try:
            # Ensure topic exists
            await self.create_topic_if_not_exists(topic)

            # Create message
            service_bus_message = ServiceBusMessage(
                body=json.dumps(message),
                content_type="application/json",
                message_id=str(UUID(int=len(self.pending_responses))),
                correlation_id=message.get("correlation_id"),
                application_properties={
                    "message_type": message.get("type", "event"),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "source": message.get("source", "unknown"),
                },
            )

            # Create sender and send message
            async with self.client.get_topic_sender(topic_name=topic) as sender:
                await sender.send_messages(service_bus_message)

            print(f"Published message to topic {topic}: {message.get('type', 'unknown')}")
            return True

        except Exception as e:
            print(f"Error publishing message to {topic}: {e}")
            return False

    async def subscribe(self, topic: str, callback: Callable) -> str:
        """
        Subscribe to messages from a topic.

        Args:
            topic: Topic name
            callback: Callback function to handle messages

        Returns:
            Subscription ID
        """
        try:
            # Generate subscription name
            subscription_name = f"sub-{UUID(int=len(self.subscriptions)).hex[:8]}"

            # Ensure topic and subscription exist
            await self.create_topic_if_not_exists(topic)
            await self.create_subscription_if_not_exists(topic, subscription_name)

            # Store subscription info
            subscription_id = str(UUID(int=len(self.subscriptions)))
            self.subscriptions[subscription_id] = {
                "topic": topic,
                "subscription_name": subscription_name,
                "callback": callback,
            }

            # Start message handler in background
            asyncio.create_task(self._message_handler(topic, subscription_name, callback))

            print(f"Subscribed to topic {topic} with ID {subscription_id}")
            return subscription_id

        except Exception as e:
            print(f"Error subscribing to {topic}: {e}")
            raise

    async def _message_handler(self, topic: str, subscription_name: str, callback: Callable):
        """Handle incoming messages"""
        try:
            async with self.client.get_subscription_receiver(
                topic_name=topic, subscription_name=subscription_name, max_wait_time=5  # seconds
            ) as receiver:

                async for message in receiver:
                    try:
                        # Parse message
                        message_body = json.loads(str(message))

                        # Call callback
                        await callback(message_body)

                        # Complete message
                        await receiver.complete_message(message)

                        # Handle request-response pattern
                        correlation_id = message.correlation_id
                        if correlation_id and correlation_id in self.pending_responses:
                            future = self.pending_responses.pop(correlation_id)
                            if not future.done():
                                future.set_result(message_body)

                    except Exception as e:
                        print(f"Error processing message: {e}")
                        # Abandon message for retry
                        await receiver.abandon_message(message)

        except Exception as e:
            print(f"Error in message handler for {topic}/{subscription_name}: {e}")

    async def unsubscribe(self, subscription_id: str) -> bool:
        """
        Unsubscribe from messages.

        Args:
            subscription_id: Subscription ID

        Returns:
            True if successful
        """
        if subscription_id in self.subscriptions:
            # Remove subscription
            del self.subscriptions[subscription_id]
            print(f"Unsubscribed {subscription_id}")
            return True
        return False

    async def request_response(
        self, topic: str, message: Dict[str, Any], timeout: int = 30
    ) -> Optional[Dict[str, Any]]:
        """
        Send a request and wait for response (request-response pattern).

        Args:
            topic: Topic to publish request to
            message: Request message
            timeout: Timeout in seconds

        Returns:
            Response message if received, None otherwise
        """
        try:
            # Generate correlation ID
            correlation_id = str(UUID(int=len(self.pending_responses)))
            message["correlation_id"] = correlation_id
            message["reply_to"] = f"responses/{correlation_id}"

            # Create future for response
            loop = asyncio.get_event_loop()
            future = loop.create_future()
            self.pending_responses[correlation_id] = future

            # Subscribe to response topic
            response_topic = f"responses/{correlation_id}"
            await self.create_topic_if_not_exists(response_topic)

            # Send request
            success = await self.publish(topic, message)
            if not success:
                future.cancel()
                self.pending_responses.pop(correlation_id, None)
                return None

            # Wait for response with timeout
            try:
                response = await asyncio.wait_for(future, timeout=timeout)
                return response
            except asyncio.TimeoutError:
                print(f"Request timeout after {timeout} seconds")
                future.cancel()
                return None
            finally:
                self.pending_responses.pop(correlation_id, None)
                # Clean up response topic
                await self._cleanup_topic(response_topic)

        except Exception as e:
            print(f"Error in request-response: {e}")
            return None

    async def _cleanup_topic(self, topic: str):
        """Clean up temporary topic"""
        try:
            # In production, you might want to keep topics for a while
            # or have a cleanup job
            pass
        except Exception as e:
            print(f"Error cleaning up topic {topic}: {e}")

    async def send_to_queue(self, queue_name: str, message: Dict[str, Any]) -> bool:
        """
        Send a message to a queue.

        Args:
            queue_name: Queue name
            message: Message dictionary

        Returns:
            True if successful
        """
        try:
            # Create queue if it doesn't exist
            try:
                await self.admin_client.create_queue(queue_name)
                print(f"Created queue: {queue_name}")
            except Exception:
                # Queue might already exist
                pass

            # Create message
            service_bus_message = ServiceBusMessage(
                body=json.dumps(message), content_type="application/json"
            )

            # Send to queue
            async with self.client.get_queue_sender(queue_name=queue_name) as sender:
                await sender.send_messages(service_bus_message)

            print(f"Sent message to queue {queue_name}")
            return True

        except Exception as e:
            print(f"Error sending to queue {queue_name}: {e}")
            return False

    async def receive_from_queue(self, queue_name: str, callback: Callable, max_messages: int = 10):
        """
        Receive messages from a queue.

        Args:
            queue_name: Queue name
            callback: Callback function
            max_messages: Maximum messages to receive at once
        """
        try:
            async with self.client.get_queue_receiver(
                queue_name=queue_name, max_wait_time=5
            ) as receiver:

                async for message in receiver:
                    try:
                        message_body = json.loads(str(message))
                        await callback(message_body)
                        await receiver.complete_message(message)
                    except Exception as e:
                        print(f"Error processing queue message: {e}")
                        await receiver.abandon_message(message)

        except Exception as e:
            print(f"Error receiving from queue {queue_name}: {e}")

    async def get_topic_stats(self, topic_name: str) -> Dict[str, Any]:
        """Get statistics for a topic"""
        try:
            runtime_props = await self.admin_client.get_topic_runtime_properties(topic_name)

            return {
                "topic_name": topic_name,
                "size_in_bytes": runtime_props.size_in_bytes,
                "scheduled_message_count": runtime_props.scheduled_message_count,
                "subscription_count": runtime_props.subscription_count,
                "accessed_at": runtime_props.accessed_at.isoformat(),
                "created_at": runtime_props.created_at.isoformat(),
                "updated_at": runtime_props.updated_at.isoformat(),
            }
        except Exception as e:
            print(f"Error getting topic stats: {e}")
            return {}

    async def cleanup(self):
        """Clean up resources"""
        try:
            # Cancel all pending responses
            for future in self.pending_responses.values():
                if not future.done():
                    future.cancel()

            self.pending_responses.clear()

            # Close clients
            if self.client:
                await self.client.close()
            if self.admin_client:
                await self.admin_client.close()

            print("Cleaned up Service Bus client")

        except Exception as e:
            print(f"Error cleaning up Service Bus client: {e}")
