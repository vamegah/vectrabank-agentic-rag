# Log aggregator
# src/monitoring/logging/log_aggregator.py
"""
Log aggregation and forwarding to Azure Log Analytics
"""

import asyncio
import json
import time
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
import aiohttp
from queue import Queue
from threading import Thread, Lock
import gzip
import base64
import hmac
import hashlib
import urllib.parse

from api.v1.schemas import requests


@dataclass
class AggregatedLogBatch:
    """Batch of logs for aggregation"""

    logs: List[Dict[str, Any]]
    timestamp: datetime
    source_component: str
    batch_id: str

    def to_azure_format(self) -> Dict[str, Any]:
        """Convert to Azure Log Analytics format"""
        return {
            "batch_id": self.batch_id,
            "timestamp": self.timestamp.isoformat() + "Z",
            "source": self.source_component,
            "log_count": len(self.logs),
            "logs": self.logs,
        }


class LogAggregator:
    """Aggregates logs and sends to Azure Log Analytics"""

    def __init__(
        self,
        workspace_id: str,
        shared_key: str,
        log_type: str = "VectraBankAgenticLogs",
        batch_size: int = 100,
        flush_interval_seconds: int = 30,
        max_retries: int = 3,
    ):
        self.workspace_id = workspace_id
        self.shared_key = shared_key
        self.log_type = log_type
        self.batch_size = batch_size
        self.flush_interval = flush_interval_seconds
        self.max_retries = max_retries

        # Azure Log Analytics API endpoint
        self.api_url = (
            f"https://{workspace_id}.ods.opinsights.azure.com/api/logs?api-version=2016-04-01"
        )

        # Queues for batching
        self.log_queue = Queue()
        self.batch_queue = Queue()

        # Threading
        self.aggregator_thread = None
        self.sender_thread = None
        self.running = False
        self.lock = Lock()

        # Statistics
        self.stats = {
            "logs_received": 0,
            "batches_sent": 0,
            "logs_sent": 0,
            "errors": 0,
            "last_success": None,
        }

    def start(self):
        """Start the aggregator threads"""
        with self.lock:
            if not self.running:
                self.running = True
                self.aggregator_thread = Thread(target=self._aggregate_logs, daemon=True)
                self.sender_thread = Thread(target=self._send_batches, daemon=True)

                self.aggregator_thread.start()
                self.sender_thread.start()
                print("Log aggregator started")

    def stop(self):
        """Stop the aggregator threads"""
        with self.lock:
            if self.running:
                self.running = False
                # Flush remaining logs
                self._flush_batch()

                if self.aggregator_thread:
                    self.aggregator_thread.join(timeout=5)
                if self.sender_thread:
                    self.sender_thread.join(timeout=5)
                print("Log aggregator stopped")

    def add_log(self, log_entry: Dict[str, Any]):
        """Add a log entry to the queue"""
        self.log_queue.put(log_entry)
        self.stats["logs_received"] += 1

    def _aggregate_logs(self):
        """Aggregate logs into batches"""
        current_batch = []
        last_flush = time.time()

        while self.running:
            try:
                # Try to get log from queue with timeout
                try:
                    log_entry = self.log_queue.get(timeout=1)
                    current_batch.append(log_entry)
                except:
                    log_entry = None

                # Check if we should flush the batch
                current_time = time.time()
                should_flush = (
                    len(current_batch) >= self.batch_size
                    or (current_time - last_flush) >= self.flush_interval
                )

                if should_flush and current_batch:
                    self._create_batch(current_batch)
                    current_batch = []
                    last_flush = current_time

                if log_entry:
                    self.log_queue.task_done()

            except Exception as e:
                print(f"Error in log aggregator: {e}")
                time.sleep(1)

    def _create_batch(self, logs: List[Dict[str, Any]]):
        """Create a batch from logs"""
        batch = AggregatedLogBatch(
            logs=logs,
            timestamp=datetime.now(timezone.utc),
            source_component="vectrabank-log-aggregator",
            batch_id=f"batch_{int(time.time())}_{len(logs)}",
        )
        self.batch_queue.put(batch)

    def _flush_batch(self):
        """Flush any remaining logs"""
        if not self.log_queue.empty():
            logs = []
            while not self.log_queue.empty():
                try:
                    logs.append(self.log_queue.get_nowait())
                except:
                    break

            if logs:
                self._create_batch(logs)

    def _send_batches(self):
        """Send batches to Azure Log Analytics"""
        while self.running:
            try:
                batch = self.batch_queue.get(timeout=5)
                if batch:
                    self._send_to_azure(batch)
                    self.stats["batches_sent"] += 1
                    self.stats["logs_sent"] += len(batch.logs)
                    self.stats["last_success"] = datetime.now(timezone.utc)

                self.batch_queue.task_done()

            except Exception as e:
                print(f"Error in batch sender: {e}")
                time.sleep(1)

    def _send_to_azure(self, batch: AggregatedLogBatch):
        """Send batch to Azure Log Analytics"""
        for attempt in range(self.max_retries):
            try:
                # Prepare data
                json_data = json.dumps(batch.to_azure_format())
                body = gzip.compress(json_data.encode("utf-8"))

                # Build signature
                date = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
                content_length = str(len(body))

                string_to_hash = (
                    f"POST\n{content_length}\napplication/json\nx-ms-date:{date}\n/api/logs"
                )
                string_to_hash = string_to_hash.lower()

                bytes_to_hash = bytes(string_to_hash, encoding="utf-8")
                decoded_key = base64.b64decode(self.shared_key)
                encoded_hash = base64.b64encode(
                    hmac.new(decoded_key, bytes_to_hash, digestmod=hashlib.sha256).digest()
                ).decode()

                signature = f"SharedKey {self.workspace_id}:{encoded_hash}"

                # Build headers
                headers = {
                    "Content-Type": "application/json",
                    "Authorization": signature,
                    "Log-Type": self.log_type,
                    "x-ms-date": date,
                    "time-generated-field": "timestamp",
                }

                # Send request
                response = requests.post(self.api_url, data=body, headers=headers, timeout=30)

                if response.status_code == 200:
                    print(f"Successfully sent batch {batch.batch_id} to Azure Log Analytics")
                    return
                else:
                    print(f"Azure Log Analytics error: {response.status_code} - {response.text}")

            except Exception as e:
                print(f"Attempt {attempt + 1} failed: {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(2**attempt)  # Exponential backoff
                else:
                    self.stats["errors"] += 1
                    print(
                        f"Failed to send batch {batch.batch_id} after {self.max_retries} attempts"
                    )

    def get_stats(self) -> Dict[str, Any]:
        """Get aggregator statistics"""
        return {
            **self.stats,
            "queue_size": self.log_queue.qsize(),
            "batch_queue_size": self.batch_queue.qsize(),
            "running": self.running,
        }
