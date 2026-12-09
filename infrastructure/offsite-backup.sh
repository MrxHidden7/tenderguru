#!/bin/bash
# Copy the newest local backup to an S3 bucket, then check the copy is there at the same size.
# Run after each nightly backup (tenderguru-backup.service). It does nothing until TENDERGURU_BACKUP_BUCKET is set in
# /opt/tenderguru/service.env, and needs the instance's IAM role to allow s3:PutObject and s3:GetObject on that bucket
# (see docs/aws-deployment.md, "Off-server backups"). The master key in service.env is NEVER uploaded: keep it somewhere
# other than the backup bucket, or a stolen backup could be opened.
set -euo pipefail
ENVFILE=/opt/tenderguru/service.env
setting() { grep "^$1=" "$ENVFILE" 2>/dev/null | head -n1 | cut -d= -f2- | tr -d '"' || true; }

bucket=$(setting TENDERGURU_BACKUP_BUCKET)
if [ -z "$bucket" ]; then
  echo "Off-server backup is not set up (TENDERGURU_BACKUP_BUCKET is empty); nothing uploaded."
  exit 0
fi
case "$bucket" in *[!a-z0-9.-]*) echo "TENDERGURU_BACKUP_BUCKET is not a valid bucket name." >&2; exit 1 ;; esac
prefix=$(setting TENDERGURU_BACKUP_PREFIX); prefix=${prefix:-tenderguru}
export AWS_DEFAULT_REGION=${AWS_DEFAULT_REGION:-$(setting AWS_REGION)}
export AWS_DEFAULT_REGION=${AWS_DEFAULT_REGION:-ap-south-1}
command -v aws >/dev/null || { echo "The AWS CLI is not installed on this host." >&2; exit 1; }

file=$(ls -1t /opt/tenderguru/backups/tenderguru-*.sqlite3.gz 2>/dev/null | head -n1 || true)
[ -n "$file" ] || { echo "No local backup to upload." >&2; exit 1; }
key="$prefix/$(basename "$file")"

aws s3 cp "$file" "s3://$bucket/$key" --sse AES256 --only-show-errors
remote=$(aws s3api head-object --bucket "$bucket" --key "$key" --query ContentLength --output text)
local_size=$(stat -c %s "$file")
if [ "$remote" != "$local_size" ]; then
  echo "Upload check failed: $remote bytes in S3, $local_size locally." >&2
  exit 1
fi
docker exec tenderguru sh -c 'date +%s > /data/offsite-last'
echo "OFFSITE_OK s3://$bucket/$key ($local_size bytes)"
