# Semantic Knowledge Search — Evaluation Report

> **Note:** Relevance labels are manually prepared for this small demonstration dataset.

## Summary Metrics

- **Total Queries:** 20
- **Recall@5:** 1.0000
- **Recall@10:** 1.0000
- **Mean Reciprocal Rank (MRR):** 0.9125
- **Average Search Latency:** 36.96 ms

## Per-Query Results

| ID | Query | Expected | Top-1 Retrieved | Hit@5 | Hit@10 | RR | Latency (ms) |
|---|---|---|---|---|---|---|---|
| Q01 | How do I handle failed Kafka consumers? | kafka_design.md, kafka_api.md, kafka_configuration.md | kafka_design.md | Yes | Yes | 1.0000 | 135.89 |
| Q02 | How does PostgreSQL handle transactions? | postgresql_transactions.md, postgresql_mvcc_intro.md, postgresql_transaction_iso.md | postgresql_transactions.md | Yes | Yes | 1.0000 | 11.75 |
| Q03 | How does Python manage exceptions? | python_errors_exceptions.md | python_errors_exceptions.md | Yes | Yes | 1.0000 | 12.18 |
| Q04 | How does Spark perform distributed processing? | spark_rdd_programming.md, spark_cluster_overview.md | spark_rdd_programming.md | Yes | Yes | 1.0000 | 14.46 |
| Q05 | What happens when a Kafka consumer group rebalances? | kafka_design.md, kafka_implementation.md, kafka_configuration.md | kafka_ops.md | Yes | Yes | 0.2500 | 43.79 |
| Q06 | How does Multiversion Concurrency Control (MVCC) work in PostgreSQL? | postgresql_mvcc_intro.md, postgresql_transaction_iso.md | postgresql_mvcc_intro.md | Yes | Yes | 1.0000 | 35.83 |
| Q07 | What index types are supported in PostgreSQL? | postgresql_indexes_types.md, postgresql_indexes_intro.md | postgresql_indexes_types.md | Yes | Yes | 1.0000 | 29.20 |
| Q08 | How do I use EXPLAIN ANALYZE to inspect query execution plans in PostgreSQL? | postgresql_using_explain.md | postgresql_using_explain.md | Yes | Yes | 1.0000 | 23.20 |
| Q09 | Why is routine VACUUM necessary in PostgreSQL? | postgresql_vacuuming.md, postgresql_mvcc_intro.md | postgresql_vacuuming.md | Yes | Yes | 1.0000 | 102.03 |
| Q10 | How does Write-Ahead Logging (WAL) ensure crash recovery in PostgreSQL? | postgresql_wal_intro.md | postgresql_wal_intro.md | Yes | Yes | 1.0000 | 12.22 |
| Q11 | How do coroutines and tasks work in Python asyncio? | python_asyncio.md | python_asyncio.md | Yes | Yes | 1.0000 | 17.52 |
| Q12 | How do Python dataclasses reduce boilerplate for storing data? | python_dataclasses.md | python_classes.md | Yes | Yes | 0.5000 | 19.12 |
| Q13 | How should I configure Python logging handlers and formatters? | python_logging.md | python_logging.md | Yes | Yes | 1.0000 | 54.52 |
| Q14 | How does Python inheritance and method resolution order work in classes? | python_classes.md | python_classes.md | Yes | Yes | 1.0000 | 50.74 |
| Q15 | How does Apache Kafka replicate partitions and handle leader election? | kafka_design.md, kafka_implementation.md | kafka_design.md | Yes | Yes | 1.0000 | 24.95 |
| Q16 | How does Kafka Connect integrate external data systems with Kafka? | kafka_connect.md | kafka_api.md | Yes | Yes | 0.5000 | 81.46 |
| Q17 | How does Kafka Streams process stateful transformations and windowing? | kafka_streams_architecture.md | kafka_streams_architecture.md | Yes | Yes | 1.0000 | 12.22 |
| Q18 | How does Spark Structured Streaming handle event-time watermarks? | spark_structured_streaming.md | spark_structured_streaming.md | Yes | Yes | 1.0000 | 17.64 |
| Q19 | How can I tune Spark memory management and serialization performance? | spark_tuning.md, spark_configuration.md | spark_tuning.md | Yes | Yes | 1.0000 | 17.62 |
| Q20 | How do I submit a Spark application to a cluster with spark-submit? | spark_submitting_apps.md, spark_cluster_overview.md | spark_submitting_apps.md | Yes | Yes | 1.0000 | 22.80 |
