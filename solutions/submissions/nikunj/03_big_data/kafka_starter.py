"""
=============================================================
StackUp Engineering Academy — Data Engineering Assessment
Starter File: kafka_starter.py
Pillar: Big Data Processing — Task 3.2
=============================================================

SCENARIO
--------
The project management platform emits real-time events whenever key actions
occur (escalations, status changes, budget updates). Instead of batch files,
these now arrive as a live Kafka stream.

You will build a producer that simulates the event stream and a consumer
that reads, processes, and writes events to a local sink.

ARCHITECTURE
------------
  Simulator → [Kafka Topic: presight.project.events] → Consumer → outputs/kafka/

TASKS
-----
  Task 3.2a → Configure Kafka producer and consumer (see config below)
  Task 3.2b → Implement the producer to stream events from the JSONL file
  Task 3.2c → Implement the consumer to read and process events
  Task 3.2d → Consumer must: filter high-severity escalations and write them
               to a separate topic: presight.escalations.critical
  Task 3.2e → Write a summary of consumed events to outputs/kafka/summary.json

HOW TO RUN
----------
  Ensure Kafka is running (docker-compose up -d)

  Terminal 1 — Producer:
    python starter_files/kafka_starter.py --mode producer

  Terminal 2 — Consumer:
    python starter_files/kafka_starter.py --mode consumer

  Or run both in the same process (for testing):
    python starter_files/kafka_starter.py --mode both
"""

import json
import os
import time
import argparse
import logging
from datetime import datetime

from kafka import KafkaProducer, KafkaConsumer, KafkaAdminClient
from kafka.admin import NewTopic
from kafka.errors import TopicAlreadyExistsError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger(__name__)

# ── Paths ──────────────────────────────────────────────────────────────────────
def _find_repo_root():
    """Walk up from this file until the folder that contains 'datasets/' is found."""
    folder = os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.isdir(os.path.join(folder, "datasets")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            raise RuntimeError("Project root not found: no 'datasets' folder above this file")
        folder = parent


BASE_DIR = _find_repo_root()
EVENTS_FILE     = os.path.join(BASE_DIR, "datasets", "events_stream", "events_2025_01.jsonl")
OUTPUT_DIR      = os.path.join(BASE_DIR, "outputs", "kafka")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── Kafka config ───────────────────────────────────────────────────────────────
KAFKA_BOOTSTRAP  = "localhost:9092"
TOPIC_EVENTS     = "presight.project.events"
TOPIC_ESCALATIONS = "presight.escalations.critical"


# ==============================================================================
# SETUP — Create Kafka topics
# ==============================================================================

def create_topics():
    """
    Create the required Kafka topics if they don't already exist.

    Topics to create:
      - presight.project.events        (partitions=3, replication_factor=1)
      - presight.escalations.critical  (partitions=1, replication_factor=1)

    TODO:
      - Use KafkaAdminClient
      - Handle the case where topics already exist gracefully
    """

    admin = KafkaAdminClient(bootstrap_servers=KAFKA_BOOTSTRAP)

    topics = [
        NewTopic(name=TOPIC_EVENTS, num_partitions=3, replication_factor=1),
        NewTopic(name=TOPIC_ESCALATIONS, num_partitions=1, replication_factor=1),
    ]

    for topic in topics:
        try:
            admin.create_topics(new_topics=[topic])
            logger.info("Created topic: %s", topic.name)
        except TopicAlreadyExistsError:
            logger.info("Topic already exists: %s", topic.name)

    admin.close()


# ==============================================================================
# PRODUCER
# ==============================================================================

def build_producer():
    """
    Build and return a KafkaProducer.

    TODO:
      - Bootstrap to KAFKA_BOOTSTRAP
      - Serialise message values as JSON (utf-8 encoded)
      - Set a sensible request_timeout_ms
    """
    producer = KafkaProducer(
        bootstrap_servers=KAFKA_BOOTSTRAP,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        key_serializer=lambda k: k.encode("utf-8"),
        request_timeout_ms=30000,
    )
    return producer


def run_producer(producer, events_file: str, delay_seconds: float = 0.05):
    """
    Read events from the JSONL file and produce them to Kafka one by one,
    simulating a real-time stream.

    TODO:
      - Read each line from events_file
      - Parse it as JSON
      - Add a 'produced_at' timestamp to the message
      - Send to TOPIC_EVENTS using event_type as the message key
      - Log each message sent (event_id and event_type)
      - Sleep delay_seconds between messages to simulate stream rate
      - Flush and close the producer when done
    """
    logger.info("Starting producer — streaming events from: %s", events_file)

    sent = 0
    with open(events_file, "r") as f:
        for line in f:
            if not line.strip():
                continue
            event = json.loads(line)
            event["produced_at"] = datetime.utcnow().isoformat() + "Z"
            producer.send(TOPIC_EVENTS, key=event["event_type"], value=event)
            sent += 1
            if sent % 100 == 0:
                logger.info("Sent %d messages (latest: %s, %s)", sent, event["event_id"], event["event_type"])
            time.sleep(delay_seconds)

    producer.flush()
    producer.close()
    logger.info("Producer finished. Total messages sent: %d", sent)
    return sent


# ==============================================================================
# CONSUMER
# ==============================================================================

def build_consumer(topic: str):
    """
    Build and return a KafkaConsumer subscribed to a given topic.

    TODO:
      - Bootstrap to KAFKA_BOOTSTRAP
      - Set group_id to 'presight-assessment-consumer'
      - Deserialise message values from JSON
      - Set auto_offset_reset to 'earliest' (so we read from the beginning)
      - Set consumer_timeout_ms to 10000 (stop after 10s of no messages)
    """
    consumer = KafkaConsumer(
        topic,
        bootstrap_servers=KAFKA_BOOTSTRAP,
        group_id="presight-assessment-consumer",
        value_deserializer=lambda m: json.loads(m.decode("utf-8")),
        auto_offset_reset="earliest",
        consumer_timeout_ms=10000,
    )
    return consumer


def run_consumer(consumer):
    """
    Consume events from TOPIC_EVENTS and process them.

    TODO:
      - Consume all messages from the topic
      - For each message:
          a) Log the event_id, event_type, and project_id
          b) If event_type == 'escalation_raised' AND severity == 'Critical':
               → Forward to TOPIC_ESCALATIONS (produce a new message)
          c) Accumulate a summary dict:
               { event_type: count } for all consumed messages
      - After consuming, write the summary to outputs/kafka/summary.json
      - Return the summary dict
    """
    logger.info("Starting consumer — listening on: %s", TOPIC_EVENTS)

    summary = {}

    forward_producer = KafkaProducer(
        bootstrap_servers=KAFKA_BOOTSTRAP,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
    )

    total_consumed = 0
    forwarded = 0
    first_time = None
    last_time = None

    for message in consumer:
        now = time.time()
        if first_time is None:
            first_time = now
        last_time = now

        event = message.value
        total_consumed += 1
        event_type = event["event_type"]
        summary[event_type] = summary.get(event_type, 0) + 1

        if total_consumed % 100 == 0:
            logger.info(
                "Consumed %d messages (latest: %s, %s, %s)",
                total_consumed, event["event_id"], event_type, event["project_id"],
            )

        payload = event.get("payload") or {}
        if event_type == "escalation_raised" and payload.get("severity") == "Critical":
            forward_producer.send(TOPIC_ESCALATIONS, value=event)
            forwarded += 1

    forward_producer.flush()
    forward_producer.close()
    consumer.close()

    if first_time is not None and last_time > first_time:
        throughput = total_consumed / (last_time - first_time)
    else:
        throughput = 0.0

    logger.info(
        "Consumer finished. Consumed: %d, forwarded critical escalations: %d, throughput: %.1f msgs/sec",
        total_consumed, forwarded, throughput,
    )

    # Write summary
    summary_path = os.path.join(OUTPUT_DIR, "summary.json")
    with open(summary_path, "w") as f:
                json.dump({
            "run_at": datetime.utcnow().isoformat(),
            "topic": TOPIC_EVENTS,
            "total_messages_consumed": total_consumed,
            "event_counts": summary,
            "critical_escalations_forwarded": forwarded,
            "throughput_msgs_per_sec": round(throughput, 2),
        }, f, indent=2)
    logger.info("Summary written to: %s", summary_path)

    return summary


# ==============================================================================
# ENTRY POINT
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(description="Kafka assessment — producer/consumer")
    parser.add_argument(
        "--mode",
        choices=["producer", "consumer", "both"],
        default="both",
        help="Run as producer, consumer, or both"
    )
    args = parser.parse_args()

    create_topics()

    if args.mode == "producer":
        producer = build_producer()
        run_producer(producer, EVENTS_FILE)

    elif args.mode == "consumer":
        consumer = build_consumer(TOPIC_EVENTS)
        run_consumer(consumer)

    elif args.mode == "both":
        # For testing: produce first, then consume
        producer = build_producer()
        run_producer(producer, EVENTS_FILE)

        consumer = build_consumer(TOPIC_EVENTS)
        summary  = run_consumer(consumer)
        print("\nEvent summary:",         json.dump({
            "run_at": datetime.utcnow().isoformat(),
            "topic": TOPIC_EVENTS,
            "total_messages_consumed": total_consumed,
            "event_counts": summary,
            "critical_escalations_forwarded": forwarded,
            "throughput_msgs_per_sec": round(throughput, 2),
        }, f, indent=2))


if __name__ == "__main__":
    main()
