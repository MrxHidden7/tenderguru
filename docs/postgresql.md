# PostgreSQL deployment and migration

TenderGuru supports PostgreSQL 17 as a central catalogue through `TENDERGURU_DATABASE_URL`. Leaving that variable empty retains SQLite. Application SQL values remain bound parameters. PostgreSQL transactions protect multi-statement updates; existing SQLite `BEGIN IMMEDIATE` decisions use a transaction-scoped advisory lock shared by application processes. This conservative lock serializes protected budget/account decisions and job claims across hosts; it is not a high-throughput autoscaling design.

## Configure a new installation

Provide the database URL as a runtime secret to the API, worker and Beat services. Do not commit credentials. With RDS, use `sslmode=verify-full` and a mounted AWS RDS CA bundle through `sslrootcert`; network access should be private and limited to the application security group. The application role needs schema creation rights during initialization. Database/user provisioning, certificates, IAM, Secrets Manager and RDS resources are not created by this change.

`docker compose up --build -d` accepts the same `TENDERGURU_DATABASE_URL` environment variable on all three application services. A PostgreSQL server must already exist; the default Compose file does not create one. The API also receives the document bucket setting, and workers receive the same optional AI master key so encrypted keys remain readable. Keep exactly one Beat scheduler.

PostgreSQL catalogue reads do not use SQLite file timestamps for caching. Epoch values use double precision and integer counters/IDs use 64-bit columns. JSON document lookup and source indexes use PostgreSQL JSON expressions. Replacements use primary-key upserts, preserving foreign-key dependents rather than deleting/reinserting their parent.

## Move an existing SQLite installation

1. Back up the current catalogue and retain the AI master key separately. Preserve local document files and authorized session profiles as well; database migration does not copy these files.
2. Stop source workers, the scheduler and web writes before the final migration. The command copies a consistent snapshot, but it cannot include later writes made after that snapshot.
3. Provision an **empty** PostgreSQL database. Set its URL securely as `TENDERGURU_DATABASE_URL` in the migration environment.
4. Run `python -m services.api.migrate_postgres /data/tenderguru.sqlite3` from the updated application image, with the original volume mounted. The SQLite source is opened read-only.
5. The command checks SQLite integrity/foreign keys, creates the current schema and copies tables in dependency order. It verifies every row through count and SHA-256 fingerprints, including binary vault files, then advances identity sequences. Schema creation and data copy commit in one transaction. Any failure rolls back the destination. A nonempty destination is refused.
6. Start API/worker/Beat with that destination URL. Check sign-in, saved tenders, teams, documents, source jobs and the Admin queue before reopening access. Retain the untouched SQLite backup for rollback; do not resume writes in both databases.

The migration rejects unknown source tables and mismatched schemas. It does not merge two existing databases, drop existing data or automatically change a production environment variable. Printed verification reports contain table names, row counts and fingerprints, without user records or credentials.

## Backups and restoration

In PostgreSQL mode the daily job runs `pg_dump` with an exported repeatable-read snapshot. It produces a custom-format `.pgdump` archive and a `.pgdump.json` manifest containing consistent table counts and the archive SHA-256. Credentials are passed in the child environment, not command arguments or logs. Both images include PostgreSQL client tools. The archive is checked with `pg_restore --list`; this validates the archive catalogue, **not a complete restoration**. Retention removes archive/manifest pairs after a successful backup.

Copy archives and manifests to private off-server storage and enable RDS automated backups/PITR independently. Existing SQLite-only systemd/offsite/update scripts are not PostgreSQL deployment tools. Do not run them on the PostgreSQL stack.

Restore into a separate empty database with matching-version `pg_restore --single-transaction --no-owner --no-privileges`, using a securely configured `PGDATABASE`/libpq environment. Compare archive SHA-256 and restored table counts with the manifest, then run application acceptance checks before switching traffic. SQLite's file replacement restore command deliberately refuses to operate in PostgreSQL mode.

## Acceptance and remaining limits

CI runs application workflows against a real PostgreSQL 17 service in disposable test schemas. A separate migration acceptance test checks full data fingerprints, binary files, identity advancement, rejection of nonempty destinations rollback after invalid source JSON, and a full archive restoration with table-count and binary-file checks. Eight competing worker claims are tested to yield one owner. SQLite regression tests continue independently.

PostgreSQL removes the local-file catalogue dependency. Full production autoscaling remains incomplete: authorized browser session provisioning, shared files/S3 configuration, distributed application request limits, AWS resources, deployment secrets, monitoring and source-specific acceptance still need operational validation. This change does not deploy to AWS or establish complete live tender coverage.
