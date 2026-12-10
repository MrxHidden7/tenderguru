# Push to GitHub and deploy TenderGuru on AWS

## GitHub

Extract the release ZIP. Push the contents of the `tenderguru` directory to your repository root, including `.github`. The verification workflow runs API tests, browser tests, a container build, and Android and iOS JavaScript bundle exports. It does not require AWS or Anthropic credentials.

## AWS prerequisites

Use a VPC with two public subnets in different Availability Zones for the load balancer, plus an app subnet with NAT access for the EC2 host. The instance needs outbound connectivity to S3, Systems Manager, the Docker image and package registries, and any procurement sources and Claude you enable. Obtain an ACM certificate covering the application hostname in the same region. Upload this release ZIP to a private S3 bucket using SSE-S3 and a versioned artifact key. Keep the `tenderguru/` folder at the root of the ZIP.

## Create the stack

In AWS CloudFormation, choose **Create stack** and upload `infrastructure/aws.yml`. Fill in the VPC, subnets, domain, ACM certificate ARN, S3 bucket and release ZIP key. Acknowledge IAM resource creation. For automatic source checks, choose `true` for `EnableDistrictSync`.

The template provisions a private EC2 instance with Systems Manager access, encrypted storage, an HTTPS Application Load Balancer, and an HTTP-to-HTTPS redirect. Point the application hostname to the load balancer DNS output using your DNS provider's alias or CNAME record. Wait for the target group to become healthy and check `https://<your-domain>/api/health`. If the target remains unhealthy, connect through Systems Manager and inspect `/var/log/cloud-init-output.log` and `sudo docker logs tenderguru`. Stack creation can complete before the container is healthy.

## Configure the operator and Claude

Create your operator account in the web app. On the AWS host, grant access with:

```sh
sudo docker exec tenderguru python -m services.api.operator grant you@example.com
```

Set `ANTHROPIC_API_KEY` and `TENDERGURU_CLAUDE_MODEL` in the root-owned `/opt/tenderguru/service.env` on the private host, using values from your credential store. Keep the credentials out of GitHub, ZIPs, stack parameters and shell history. Recreate the container to load the file:

```sh
sudo docker stop tenderguru
sudo docker rm tenderguru
sudo docker run -d --name tenderguru --restart unless-stopped -p 8000:8000 \
  --env-file /opt/tenderguru/service.env -v tenderguru-data:/data tenderguru:release
```

To run district connectors and registered-source discovery on demand, run `sudo docker exec tenderguru python -m services.api.all_sources`. Source failures, the discovery queue and documents awaiting extraction appear separately in the operator console. Existing records remain available after a failed source check. Website discovery does not replace dedicated connectors for protected portals or unsupported layouts.

## Data and updates

The Docker volume `tenderguru-data` stores the database on the instance's encrypted root EBS volume. The template retains that volume if EC2 is terminated. A replacement instance starts with a new volume. Schedule off-host backups and test restoration before relying on the deployment. SQLite's online backup API can take a consistent copy from the host:

```sh
sudo docker exec tenderguru python -c 'import sqlite3; src=sqlite3.connect("/data/tenderguru.sqlite3"); dst=sqlite3.connect("/data/backup.sqlite3"); src.backup(dst); dst.close(); src.close()'
sudo docker cp tenderguru:/data/backup.sqlite3 ./tenderguru-backup.sqlite3
```

Keep the backup encrypted because it includes user and session data. For a routine update, back up first, extract the next ZIP to a separate directory on the same host, build a new image tag, and recreate the container with the same environment file and data volume. Keep the last image and backup for rollback. Changing stack instance properties can replace the host.

This template is a single-instance deployment. High availability, production monitoring, application-layer rate limiting, email delivery, and the multi-service PostgreSQL/OpenSearch AWS architecture in the specification remain pending.


## Updating a running host in place

`infrastructure/update-host.sh` does the routine update described above in one step: database backup, download of the chosen branch from GitHub, image build, master-key creation for the in-app key store (if missing), container swap, health check and automatic rollback to the previous image. Run it as root on the instance, for example from Systems Manager Run Command:

```sh
curl -fsSL https://raw.githubusercontent.com/MrxHidden7/tenderguru/main/infrastructure/update-host.sh | ENABLE_SYNC=1 bash
```

`ENABLE_SYNC=1` also installs and starts the hourly district sync timer. The data volume is untouched. The CloudFormation stack is not changed by this script, so after an in-place update set the stack's `EnableDistrictSync` and artifact parameters to match what is running, or a replacement instance will start from the old release.

The master key lives only in `/opt/tenderguru/service.env` on the host. Keep a copy with your backups: without it, Claude keys stored through the Admin page cannot be decrypted after the instance is replaced.


## Off-server backups, monitoring and alerts

The nightly backup (`tenderguru-backup.timer`) keeps 14 copies on the instance's own disk. If the instance or its disk is lost, those go with it, so the newest copy can also be sent to S3. This is switched off until you set it up; nothing below was created for you.

1. Create a private S3 bucket in the same region (Block all public access on; versioning on; a lifecycle rule that expires old objects after, say, 90 days).
2. Give the instance role (the one Systems Manager already uses) this policy, replacing `BUCKET`:
   `{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":["s3:PutObject","s3:GetObject"],"Resource":"arn:aws:s3:::BUCKET/tenderguru/*"}]}`
3. On the instance, add `TENDERGURU_BACKUP_BUCKET=BUCKET` to `/opt/tenderguru/service.env` (optional `TENDERGURU_BACKUP_PREFIX`, default `tenderguru`) and restart the container (or run `update-host.sh`).
4. Check: `sudo systemctl start tenderguru-backup.service` then `journalctl -u tenderguru-backup.service -n 20` should end with `OFFSITE_OK s3://...`.

Each upload is checked against the local file size, and the script never uploads `TENDERGURU_MASTER_KEY`. Keep that key somewhere other than the backup bucket (a password manager): without it saved AI keys in a restored backup cannot be read, and with it next to the backups they would not be protected.

**Monitoring.** `tenderguru-monitor.timer` runs every 5 minutes. Inside the container, `python -m services.api.monitor check` looks for: an unreadable or empty database, a district sync that has stopped (3 hours) or is failing everywhere, no local backup in 36 hours, an off-server copy that has stopped (only when a bucket is set), and a disk over 90% full. `/opt/tenderguru/monitor.sh` also alerts if the container itself is not answering.

Alerts need somewhere to go. Set either or both in `/opt/tenderguru/service.env` (then restart the container):
- `TENDERGURU_ALERT_WEBHOOK=https://...` - a Slack, Discord or similar incoming-webhook URL (https only; sent as JSON with `text` and `content`);
- `TENDERGURU_ALERT_EMAIL=you@example.com` - needs the SMTP settings from the account-email section.

An alert is sent when the list of problems changes, when everything recovers, and once a day while a problem lasts. With neither set, problems appear only in `journalctl -u tenderguru-monitor.service`, and the unit shows as failed in `systemctl list-units --failed`. Not covered: the whole instance being off or the load balancer failing (the monitor runs on the instance, so it cannot tell you); for that use an external check such as a Route 53 health check or a free uptime service against `/api/health`.
