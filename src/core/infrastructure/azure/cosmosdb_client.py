# CosmosDB client
"""
Azure Cosmos DB client for state management and entity storage.
"""

import os
from typing import List, Dict, Optional, Any, Type, TypeVar
from uuid import UUID, uuid4
from datetime import datetime, timezone
import json

from azure.cosmos import CosmosClient, PartitionKey
from azure.cosmos.exceptions import CosmosResourceNotFoundError

from ...domain.entities.banking_entities import Customer, Account, Transaction
from ...domain.value_objects.agent_state import AgentState, AgentMemory
from ...domain.aggregates.conversation_aggregate import ConversationAggregate
from ...application.ports import (
    CustomerRepository,
    AccountRepository,
    TransactionRepository,
    AgentStateRepository,
    AgentMemoryRepository,
    ConversationRepository,
)

T = TypeVar("T")


class CosmosDBClient:
    """Base Cosmos DB client with common operations"""

    def __init__(
        self,
        endpoint: str,
        key: str,
        database_name: str = "vectrabank",
        connection_timeout: int = 30,
    ):
        self.endpoint = endpoint
        self.key = key
        self.database_name = database_name
        self.connection_timeout = connection_timeout

        # Initialize client
        self.client = CosmosClient(
            url=endpoint, credential=key, connection_timeout=connection_timeout
        )

        self.database = None
        self.containers = {}

        self._initialize_database()

    def _initialize_database(self):
        """Initialize database and containers"""
        try:
            # Create database if it doesn't exist
            self.database = self.client.create_database_if_not_exists(id=self.database_name)

            print(f"Connected to Cosmos DB database: {self.database_name}")

        except Exception as e:
            print(f"Error initializing Cosmos DB: {e}")
            raise

    def get_container(self, container_name: str, partition_key: str = "/id"):
        """Get or create a container"""
        if container_name not in self.containers:
            try:
                container = self.database.create_container_if_not_exists(
                    id=container_name,
                    partition_key=PartitionKey(path=partition_key),
                    offer_throughput=400,
                )
                self.containers[container_name] = container
                print(f"Created/accessed container: {container_name}")
            except Exception as e:
                print(f"Error creating container {container_name}: {e}")
                raise

        return self.containers[container_name]

    def _serialize_entity(self, entity: Any) -> Dict[str, Any]:
        """Serialize entity to Cosmos DB format"""
        data = entity.__dict__.copy()

        # Convert UUIDs to strings
        for key, value in data.items():
            if isinstance(value, UUID):
                data[key] = str(value)
            elif isinstance(value, datetime):
                data[key] = value.isoformat()
            elif isinstance(value, list):
                # Handle lists of entities
                data[key] = [
                    self._serialize_entity(item) if hasattr(item, "__dict__") else item
                    for item in value
                ]
            elif hasattr(value, "__dict__"):
                # Handle nested objects
                data[key] = self._serialize_entity(value)

        # Add Cosmos DB required fields
        data["id"] = str(
            getattr(
                entity,
                "id",
                getattr(
                    entity,
                    "customer_id",
                    getattr(
                        entity,
                        "account_id",
                        getattr(
                            entity,
                            "transaction_id",
                            getattr(
                                entity,
                                "agent_id",
                                getattr(
                                    entity, "memory_id", getattr(entity, "conversation_id", uuid4())
                                ),
                            ),
                        ),
                    ),
                ),
            )
        )

        return data

    def _deserialize_entity(self, data: Dict[str, Any], entity_class: Type[T]) -> T:
        """Deserialize Cosmos DB data to entity"""
        # Remove Cosmos DB internal fields
        data = data.copy()
        data.pop("_rid", None)
        data.pop("_self", None)
        data.pop("_etag", None)
        data.pop("_attachments", None)
        data.pop("_ts", None)

        # Convert string UUIDs back to UUID objects
        for key, value in data.items():
            if isinstance(value, str):
                # Try to parse as UUID
                try:
                    data[key] = UUID(value)
                except (ValueError, AttributeError):
                    # Try to parse as datetime
                    try:
                        if len(value) > 10 and "T" in value:
                            data[key] = datetime.fromisoformat(value.replace("Z", "+00:00"))
                    except (ValueError, AttributeError):
                        pass

        # Create entity instance
        return entity_class(**data)


class CosmosDBCustomerRepository(CustomerRepository):
    """Cosmos DB implementation of CustomerRepository"""

    def __init__(self, cosmos_client: CosmosDBClient):
        self.cosmos_client = cosmos_client
        self.container = cosmos_client.get_container("customers", "/customer_id")

    async def get_by_id(self, customer_id: UUID) -> Optional[Customer]:
        try:
            item = self.container.read_item(item=str(customer_id), partition_key=str(customer_id))
            return self.cosmos_client._deserialize_entity(item, Customer)
        except CosmosResourceNotFoundError:
            return None
        except Exception as e:
            print(f"Error getting customer by ID: {e}")
            return None

    async def get_by_email(self, email: str) -> Optional[Customer]:
        try:
            query = "SELECT * FROM c WHERE c.email = @email"
            parameters = [{"name": "@email", "value": email}]

            items = list(
                self.container.query_items(
                    query=query, parameters=parameters, enable_cross_partition_query=True
                )
            )

            if items:
                return self.cosmos_client._deserialize_entity(items[0], Customer)
            return None

        except Exception as e:
            print(f"Error getting customer by email: {e}")
            return None

    async def save(self, customer: Customer) -> Customer:
        try:
            data = self.cosmos_client._serialize_entity(customer)

            # Update timestamp
            data["updated_at"] = datetime.now(timezone.utc).isoformat()

            # Upsert customer
            result = self.container.upsert_item(body=data)

            return self.cosmos_client._deserialize_entity(result, Customer)

        except Exception as e:
            print(f"Error saving customer: {e}")
            raise

    async def update_risk_score(self, customer_id: UUID, new_score: float) -> bool:
        try:
            # Get existing customer
            customer = await self.get_by_id(customer_id)
            if not customer:
                return False

            # Update risk score
            customer.update_risk_score(new_score)

            # Save updated customer
            await self.save(customer)
            return True

        except Exception as e:
            print(f"Error updating risk score: {e}")
            return False

    async def search(self, criteria: Dict[str, Any]) -> List[Customer]:
        try:
            # Build query from criteria
            query_parts = []
            parameters = []

            for i, (key, value) in enumerate(criteria.items()):
                param_name = f"@param{i}"
                query_parts.append(f"c.{key} = {param_name}")
                parameters.append({"name": param_name, "value": value})

            query = "SELECT * FROM c"
            if query_parts:
                query += " WHERE " + " AND ".join(query_parts)

            items = list(
                self.container.query_items(
                    query=query, parameters=parameters, enable_cross_partition_query=True
                )
            )

            return [self.cosmos_client._deserialize_entity(item, Customer) for item in items]

        except Exception as e:
            print(f"Error searching customers: {e}")
            return []


class CosmosDBAgentStateRepository(AgentStateRepository):
    """Cosmos DB implementation of AgentStateRepository"""

    def __init__(self, cosmos_client: CosmosDBClient):
        self.cosmos_client = cosmos_client
        self.container = cosmos_client.get_container("agent_states", "/agent_id")

    async def get_state(self, agent_id: UUID) -> Optional[AgentState]:
        try:
            item = self.container.read_item(item=str(agent_id), partition_key=str(agent_id))
            return self.cosmos_client._deserialize_entity(item, AgentState)
        except CosmosResourceNotFoundError:
            return None
        except Exception as e:
            print(f"Error getting agent state: {e}")
            return None

    async def save_state(self, agent_state: AgentState) -> AgentState:
        try:
            data = self.cosmos_client._serialize_entity(agent_state)

            # Update last heartbeat
            data["last_heartbeat"] = datetime.now(timezone.utc).isoformat()

            # Upsert agent state
            result = self.container.upsert_item(body=data)

            return self.cosmos_client._deserialize_entity(result, AgentState)

        except Exception as e:
            print(f"Error saving agent state: {e}")
            raise

    async def update_status(self, agent_id: UUID, status: str) -> bool:
        try:
            # Get existing state
            agent_state = await self.get_state(agent_id)
            if not agent_state:
                return False

            # Update status
            agent_state.update_status(status)

            # Save updated state
            await self.save_state(agent_state)
            return True

        except Exception as e:
            print(f"Error updating agent status: {e}")
            return False

    async def get_by_type(self, agent_type: str) -> List[AgentState]:
        try:
            query = "SELECT * FROM c WHERE c.agent_type = @agent_type"
            parameters = [{"name": "@agent_type", "value": agent_type}]

            items = list(
                self.container.query_items(
                    query=query, parameters=parameters, enable_cross_partition_query=True
                )
            )

            return [self.cosmos_client._deserialize_entity(item, AgentState) for item in items]

        except Exception as e:
            print(f"Error getting agents by type: {e}")
            return []


# Similar implementations for other repositories...


class CosmosDBFactory:
    """Factory for creating Cosmos DB repositories"""

    def __init__(self, endpoint: str, key: str, database_name: str = "vectrabank"):
        self.cosmos_client = CosmosDBClient(endpoint, key, database_name)

    def create_customer_repository(self) -> CustomerRepository:
        return CosmosDBCustomerRepository(self.cosmos_client)

    def create_agent_state_repository(self) -> AgentStateRepository:
        return CosmosDBAgentStateRepository(self.cosmos_client)

    # Methods for other repositories...
