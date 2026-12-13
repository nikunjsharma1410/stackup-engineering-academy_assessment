"""
=============================================================
StackUp Engineering Academy — Data Engineering Assessment
Starter File: spark_starter.py
Pillar: Big Data Processing — Task 3.1
=============================================================

SCENARIO
--------
The events_stream/ folder contains a growing log of platform events emitted
by the project management system (status changes, logins, escalations,
document uploads, meetings, budget updates, task completions).

New event files will be added monthly (events_2025_01.jsonl, events_2025_02.jsonl, ...).
Your pipeline must process ALL files in the folder, not just one.

Your job is to use PySpark to process the events at scale and produce four
aggregated output tables that feed the executive analytics dashboard.

TASKS
-----
  Task 3.1a → Load and parse all JSONL files from events_stream/
  Task 3.1b → Clean and validate the event schema
  Task 3.1c → Produce four aggregated output DataFrames (see below)
  Task 3.1d → Write outputs in Parquet format to outputs/spark/

OUTPUT TABLES REQUIRED
----------------------
  1. project_activity_summary
       project_id | total_events | escalation_count | task_completions |
       last_event_timestamp | unique_users

  2. user_activity_summary
       user_id | login_count | actions_taken | projects_touched | last_active

  3. escalation_log
       event_id | project_id | raised_by | raised_at | severity |
       resolved | resolved_by | resolved_at | resolution_time_hours

  4. daily_event_volume
       event_date | event_type | event_count

HOW TO RUN
----------
  spark-submit starter_files/spark_starter.py

  Or in a notebook / local Spark session:
  exec(open('starter_files/spark_starter.py').read())
"""

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, TimestampType, MapType
)
import os
import time
from pyspark.sql import Window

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
EVENTS_DIR = os.path.join(BASE_DIR, "datasets", "events_stream")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs", "spark")


# ==============================================================================
# STEP 1 — Initialise Spark
# ==============================================================================

def get_spark_session() -> SparkSession:
    """
    Create and return a local SparkSession.

    TODO:
      - Set the app name to "PresightEventsProcessing"
      - Configure for local mode with all available cores
      - Set log level to WARN to reduce noise
    """
    spark = (
        SparkSession.builder
        .appName("PresightEventsProcessing")
        .master("local[*]")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")

    return spark


# ==============================================================================
# STEP 2 — Load events
# ==============================================================================

def load_events(spark: SparkSession, events_dir: str):
    """
    Load all JSONL files from the events_stream directory.

    Schema:
      event_id    STRING
      event_type  STRING
      project_id  STRING (nullable)
      user_id     STRING
      timestamp   TIMESTAMP
      payload     MAP<STRING, STRING>  ← the payload is a nested JSON object

    TODO:
      - Define the schema explicitly (do not use inferSchema)
      - Load all .jsonl files in events_dir using a wildcard path
      - Parse the timestamp field correctly
      - Cast the payload field appropriately
      - Return the raw DataFrame
    """
    schema = StructType([
        StructField("event_id", StringType(), True),
        StructField("event_type", StringType(), True),
        StructField("project_id", StringType(), True),
        StructField("user_id", StringType(), True),
        StructField("timestamp", TimestampType(), True),
        StructField("payload", MapType(StringType(), StringType()), True),
    ])

    df = spark.read.schema(schema).json(os.path.join(events_dir, "events_*.jsonl"))

    print(f"Loaded {df.count()} raw events")

    return df


# ==============================================================================
# STEP 3 — Validate and clean
# ==============================================================================

def validate_events(df):
    """
    Validate and clean the raw events DataFrame.

    TODO:
      - Drop rows where event_id or user_id is null
      - Drop duplicate event_ids (keep first occurrence)
      - Add a column: event_date (date only, derived from timestamp)
      - Add a column: event_hour (hour of day, derived from timestamp)
      - Log the count of rows dropped at each step
      - Return the cleaned DataFrame
    """
    count_start = df.count()
    print(f"Rows at start: {count_start}")

    # 1. Drop rows where event_id or user_id is null
    df = df.dropna(subset=["event_id", "user_id"])
    count_after_nulls = df.count()
    print(f"After dropping null event_id/user_id: {count_after_nulls} "
          f"(dropped {count_start - count_after_nulls})")

    # 2. Remove duplicate event_ids, keeping the earliest by timestamp
    window = Window.partitionBy("event_id").orderBy(F.col("timestamp").asc())
    df = (
        df.withColumn("_row_num", F.row_number().over(window))
          .filter(F.col("_row_num") == 1)
          .drop("_row_num")
    )
    count_after_dedup = df.count()
    print(f"After removing duplicate event_ids: {count_after_dedup} "
          f"(dropped {count_after_nulls - count_after_dedup})")

    # 3. Add derived columns
    df = (
        df.withColumn("event_date", F.to_date("timestamp"))
          .withColumn("event_hour", F.hour("timestamp"))
          .withColumn("event_month", F.date_format("timestamp", "yyyy-MM"))
    )

    print(f"Final clean row count: {df.count()}")
    return df


# ==============================================================================
# STEP 4 — Aggregations
# ==============================================================================

def project_activity_summary(df):
    """
    Produce a per-project activity summary.

    Required columns:
      project_id, total_events, escalation_count, task_completions,
      last_event_timestamp, unique_users

    TODO:
      - Filter out rows where project_id is null (login events)
      - Use groupBy + agg to compute each metric
      - For escalation_count: count rows where event_type = 'escalation_raised'
      - For task_completions: count rows where event_type = 'task_completed'
      - Sort by total_events descending
    """
    return (
        df.filter(F.col("project_id").isNotNull())
          .groupBy("project_id")
          .agg(
              F.count("*").alias("total_events"),
              F.sum(F.when(F.col("event_type") == "escalation_raised", 1).otherwise(0)).alias("escalation_count"),
              F.sum(F.when(F.col("event_type") == "task_completed", 1).otherwise(0)).alias("task_completions"),
              F.sum(F.when(F.col("event_type") == "document_uploaded", 1).otherwise(0)).alias("document_uploads"),
              F.max("timestamp").alias("last_event_timestamp"),
              F.countDistinct("user_id").alias("unique_users"),
              F.countDistinct("event_type").alias("unique_event_types"),
          )
          .orderBy(F.col("total_events").desc())
    )


def user_activity_summary(df):
    """
    Produce a per-user activity summary.

    Required columns:
      user_id, login_count, actions_taken, projects_touched, last_active

    TODO:
      - actions_taken = all events EXCLUDING logins
      - projects_touched = count of distinct project_ids per user (excluding nulls)
      - last_active = max timestamp per user
    """
    return (
        df.groupBy("user_id")
          .agg(
              F.sum(F.when(F.col("event_type") == "login", 1).otherwise(0)).alias("login_count"),
              F.sum(F.when(F.col("event_type") == "logout", 1).otherwise(0)).alias("logout_count"),
              F.sum(F.when(~F.col("event_type").isin("login", "logout"), 1).otherwise(0)).alias("actions_taken"),
              F.countDistinct("project_id").alias("projects_touched"),
              F.min("timestamp").alias("first_active"),
              F.max("timestamp").alias("last_active"),
              F.countDistinct("event_date").alias("active_days"),
          )
          .orderBy(F.col("actions_taken").desc())
    )


def escalation_log(df):
    """
    Build a resolved escalation log by joining escalation_raised
    and escalation_resolved events.

    Required columns:
      event_id, project_id, raised_by, raised_at, severity,
      resolved, resolved_by, resolved_at, resolution_time_hours

    TODO:
      - Filter for escalation_raised events → extract severity from payload
      - Filter for escalation_resolved events → extract resolved_by and resolution from payload
      - Join on project_id (a project can only have one open escalation at a time)
      - Compute resolution_time_hours = (resolved_at - raised_at) in hours
      - Set resolved = True/False based on whether a matching resolved event exists
    """
    raised = (
        df.filter(F.col("event_type") == "escalation_raised")
          .select(
              "event_id",
              "project_id",
              F.col("user_id").alias("raised_by"),
              F.col("timestamp").alias("raised_at"),
              F.col("payload")["severity"].alias("severity"),
          )
    )

    resolved = (
        df.filter(F.col("event_type") == "escalation_resolved")
          .select(
              F.col("project_id").alias("res_project_id"),
              F.col("timestamp").alias("resolved_at"),
              F.col("payload")["resolved_by"].alias("resolved_by"),
          )
    )

    # For each raise, find the time of the next raise on the same project
    project_window = Window.partitionBy("project_id").orderBy("raised_at")
    raised = raised.withColumn("next_raised_at", F.lead("raised_at").over(project_window))

    # Match a resolution if it is on the same project, after the raise,
    # and before the next raise on that project
    match_condition = (
        (F.col("project_id") == F.col("res_project_id"))
        & (F.col("resolved_at") >= F.col("raised_at"))
        & (F.col("next_raised_at").isNull() | (F.col("resolved_at") < F.col("next_raised_at")))
    )
    joined = raised.join(resolved, match_condition, "left")

    # If several resolutions fall in the window, keep the earliest
    first_window = Window.partitionBy("event_id").orderBy(F.col("resolved_at").asc())
    joined = (
        joined.withColumn("_rn", F.row_number().over(first_window))
              .filter(F.col("_rn") == 1)
              .drop("_rn")
    )

    return (
        joined.select(
            "event_id", "project_id", "raised_by", "raised_at", "severity",
            F.col("resolved_at").isNotNull().alias("resolved"),
            "resolved_by", "resolved_at",
            F.round(
                (F.unix_timestamp("resolved_at") - F.unix_timestamp("raised_at")) / 3600, 2
            ).alias("resolution_time_hours"),
        ).orderBy("raised_at")
    )


def daily_event_volume(df):
    """
    Produce a daily event volume breakdown by event type.

    Required columns:
      event_date, event_type, event_count

    TODO:
      - Group by event_date and event_type
      - Sort by event_date asc, event_count desc
    """
    daily = df.groupBy("event_date", "event_type").agg(F.count("*").alias("event_count"))

    cumulative_window = (
        Window.partitionBy("event_type")
              .orderBy("event_date")
              .rowsBetween(Window.unboundedPreceding, Window.currentRow)
    )

    return (
        daily.withColumn("cumulative_count", F.sum("event_count").over(cumulative_window))
             .orderBy(F.col("event_date").asc(), F.col("event_count").desc())
    )


def peak_usage_analysis(df):
    """Top 20 busiest date + hour combinations."""
    return (
        df.groupBy("event_date", "event_hour")
          .agg(
              F.count("*").alias("total_events"),
              F.countDistinct("user_id").alias("unique_users"),
              F.countDistinct("event_type").alias("event_types_per_hour"),
          )
          .orderBy(F.col("total_events").desc())
          .limit(20)
    )


# ==============================================================================
# STEP 5 — Write outputs
# ==============================================================================

def write_parquet(df, name: str, output_dir: str, partition_by=None):
    path = os.path.join(output_dir, name)

    writer = df.coalesce(1).write.mode("overwrite")
    if partition_by:
        writer = writer.partitionBy(partition_by)
    writer.parquet(path)

    row_count = df.sparkSession.read.parquet(path).count()
    print(f"Wrote {name}: {row_count} rows -> {path}")
    return row_count


# ==============================================================================
# PIPELINE ENTRY POINT
# ==============================================================================

def run_pipeline():
    pipeline_start = time.time()
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    spark = get_spark_session()

    t = time.time()
    raw   = load_events(spark, EVENTS_DIR)
    clean = validate_events(raw).cache()
    total_rows = clean.count()
    load_time = time.time() - t

    tables = [
        ("project_activity_summary", project_activity_summary(clean), None),
        ("user_activity_summary",    user_activity_summary(clean),    None),
        ("escalation_log",           escalation_log(clean),           "severity"),
        ("daily_event_volume",       daily_event_volume(clean),       "event_date"),
        ("peak_usage_analysis",      peak_usage_analysis(clean),      None),
    ]

    timings = {}
    for name, df, partition_by in tables:
        t = time.time()
        write_parquet(df, name, OUTPUT_DIR, partition_by)
        timings[name] = time.time() - t

    total_time = time.time() - pipeline_start

    print("=" * 55)
    print("PERFORMANCE BASELINE")
    print("=" * 55)
    print(f"Load + clean:  {load_time:.2f}s")
    for name, seconds in timings.items():
        print(f"{name}: {seconds:.2f}s")
    print(f"Total execution time: {total_time:.2f}s")
    print(f"Total rows processed: {total_rows}")
    print(f"Events processed per second: {total_rows / total_time:,.0f}")

    spark.stop()
    print("Spark pipeline complete.")


if __name__ == "__main__":
    run_pipeline()
