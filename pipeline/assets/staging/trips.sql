name: ingestion.trips
type: duckdb.sql

depends:
  - ingestion.trips

materialization:
  type: table
  strategy: tim_interval
  incremental_key: pickup_datetime
  time_granularity: timestamp

columns:

custom_checks:
  - name: no_duplicate_trips
    description: "Ensure no duplicate trips exist after deduplication"
    query: |
      SELECT COUNT(*) FROM (
        SELECT taxi_type, pickup_datetime, dropoff_datetime, pu_location_id, do_location_id, fare_amount
        FROM ingestion.trips
        WHERE pickup_datetime >= '{{ start_datetime }}'
          AND pickup_datetime < '{{ end_datetime }}'
        GROUP BY taxi_type, pickup_datetime, dropoff_datetime, pu_location_id, do_location_id, fare_amount
        HAVING COUNT(*) > 1
      ) duplicates
    value: 0

@bruin */

WITH deduplicated AS (
  SELECT
    *,
    ROW_NUMBER() OVER (
      PARTITION BY taxi_type, pickup_datetime, dropoff_datetime, pu_location_id, do_location_id, fare_amount
      ORDER BY extracted_at DESC
    ) as row_num
)

