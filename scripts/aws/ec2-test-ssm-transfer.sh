#!/usr/bin/env bash
set -euo pipefail
umask 077

bundle=$1
backend=$2
frontend=$3
reviewed_bucket=vr-ec2-split02e-762108242355-apne2
reviewed_account=762108242355
reviewed_region=ap-northeast-2
reviewed_instance=i-0ffa726a155252f0c
reviewed_sha=25075c7f7604c3107c4792f9aa020bdf0bd2c569
phase=first-install
session_prefix=ec2-split-02f
case "${4:-first-install}" in
  first-install) ;;
  rollback)
    reviewed_sha=ea2d189d72401c2ad1333d05b176b11b88023f93
    phase=rollback
    session_prefix=ec2-split-02g
    ;;
  *) exit 1 ;;
esac
[[ "$GITHUB_REF" = refs/heads/operation/aws-ec2-split-02e && "$GITHUB_RUN_ATTEMPT" = 1 ]]
[[ "$GITHUB_RUN_ID" =~ ^[0-9]+$ && "$backend" =~ ^sha256:[a-f0-9]{64}$ && "$frontend" =~ ^sha256:[a-f0-9]{64}$ ]]
[[ "$AWS_REGION" = "$reviewed_region" ]]
key="virtual-room/aws-ec2-test-ssm/$phase/$reviewed_sha/$GITHUB_RUN_ID/bundle.tar.gz"
session="$session_prefix-$GITHUB_RUN_ID"
role="arn:aws:iam::$reviewed_account:role/virtual-room-ec2-test-ssm-executor"
host_role="arn:aws:iam::$reviewed_account:role/virtual-room-ec2-test-ssm"
instance_arn="arn:aws:ec2:$reviewed_region:$reviewed_account:instance/$reviewed_instance"
object_arn="arn:aws:s3:::$reviewed_bucket/$key"
account_session="arn:aws:sts::$reviewed_account:assumed-role/virtual-room-ec2-test-ssm-executor/$session"
test "$(aws sts get-caller-identity --query Arn --output text)" = "$account_session"
session_user=$(aws sts get-caller-identity --query UserId --output text)
[[ "$session_user" = *":$session" ]]
if [[ "$phase" = rollback ]]; then
  aws freetier get-account-plan-state --region us-east-1 |
    python3 -c '
import json, sys
from datetime import datetime, timedelta, timezone
plan = json.load(sys.stdin)
expiry = datetime.fromisoformat(plan["accountPlanExpirationDate"])
hours = (expiry - datetime.now(timezone.utc)).total_seconds() / 3600
assert plan["accountId"] == "762108242355"
assert plan["accountPlanType"] == "FREE" and plan["accountPlanStatus"] == "ACTIVE"
assert abs(expiry - datetime.fromisoformat("2026-12-02T06:19:37+00:00")) < timedelta(seconds=1), "reviewed_expiry_mismatch"
estimate = hours * (0.09576 + 0.005 + 50 * 0.0912 / 730) + 1
assert hours > 0.5 and estimate <= 10
assert float(plan["accountPlanRemainingCredits"]["amount"]) >= estimate
print("Free plan and existing expiry confirmed within reviewed budget")
'
fi

aws ec2 describe-instances --instance-ids "$reviewed_instance" --output json |
  jq -e '.Reservations[0].Instances[0] | .State.Name == "running" and
    .MetadataOptions.HttpTokens == "required" and .MetadataOptions.HttpPutResponseHopLimit == 1 and
    [.SecurityGroups[].GroupId] == ["sg-04fe238979b1e335d"] and
    .IamInstanceProfile.Arn == "arn:aws:iam::762108242355:instance-profile/virtual-room-ec2-test-ssm" and
    any(.Tags[]; .Key == "Environment" and .Value == "aws-ec2-test-ssm")' >/dev/null
aws ec2 describe-security-groups --group-ids sg-04fe238979b1e335d |
  jq -e '.SecurityGroups | length == 1 and .[0].IpPermissions == []' >/dev/null
aws ec2 describe-volumes --volume-ids vol-022c0f7389603de35 vol-08add1ab34dc0dee1 |
  jq -e --arg id "$reviewed_instance" '.Volumes | length == 2 and all(.[]; .Encrypted and
    .VolumeType == "gp3" and .Attachments[0].InstanceId == $id and .Attachments[0].State == "attached")' >/dev/null
aws ssm describe-instance-information --filters "Key=InstanceIds,Values=$reviewed_instance" |
  jq -e '.InstanceInformationList | length == 1 and .[0].PingStatus == "Online"' >/dev/null

work=$(mktemp -d "$RUNNER_TEMP/ec2-split-02f-policy.XXXXXXXX")
s3=(aws s3api)
scope=(--bucket "$reviewed_bucket" --expected-bucket-owner "$reviewed_account")
get_policy() {
  "${s3[@]}" get-bucket-policy "${scope[@]}" --query Policy --output text | jq -S .
}
put_policy() {
  "${s3[@]}" put-bucket-policy "${scope[@]}" --policy "file://$1"
}
tls_only() {
  jq -e --arg bucket "arn:aws:s3:::$reviewed_bucket" '
    .Version == "2012-10-17" and .Statement == [{
      Sid:"OnlyTLS",Effect:"Deny",Principal:"*",Action:"s3:*",
      Resource:[$bucket,($bucket+"/*")],Condition:{Bool:{"aws:SecureTransport":"false"}}
    }]' "$1" >/dev/null
}
get_policy > "$work/before.json"
tls_only "$work/before.json"
"${s3[@]}" get-public-access-block "${scope[@]}" | jq -e '.PublicAccessBlockConfiguration | length == 4 and all(.[]; . == true)' >/dev/null
"${s3[@]}" get-bucket-encryption "${scope[@]}" |
  jq -e '.ServerSideEncryptionConfiguration.Rules[0].ApplyServerSideEncryptionByDefault.SSEAlgorithm == "AES256"' >/dev/null
"${s3[@]}" get-bucket-versioning "${scope[@]}" | jq -e '.Status == "Enabled"' >/dev/null
echo "Scoped object: $key"
if ! put_policy "$work/before.json" >/dev/null 2>&1; then
  echo 'Existing executor denied idempotent bucket-policy write; no transfer grant applied'
  exit 1
fi
get_policy | cmp -s "$work/before.json" -

version=''
granted=0
cleanup() {
  local rc=$?
  if [[ -n "$version" ]]; then
    local deleted_version
    if deleted_version=$("${s3[@]}" delete-object "${scope[@]}" --key "$key" --version-id "$version" --query VersionId --output text 2>/dev/null) &&
       [[ "$deleted_version" = "$version" ]]; then
      echo 'S3 deletion response confirmed the exact owned object version'
      if "${s3[@]}" list-object-versions "${scope[@]}" --prefix "$key" 2>/dev/null |
         jq -e --arg key "$key" 'all((.Versions[]?,.DeleteMarkers[]?); .Key != $key)' >/dev/null; then
        echo 'Owned version absence confirmed by readback'
      else
        echo 'Object version absence readback unavailable'
        if [[ "$phase" = rollback ]]; then rc=1; fi
      fi
    else
      echo 'Owned S3 object version deletion needs follow-up'
      rc=1
    fi
  fi
  if (( granted )); then
    if get_policy > "$work/cleanup.json" && cmp -s "$work/after.json" "$work/cleanup.json" &&
       put_policy "$work/before.json" >/dev/null 2>&1 && get_policy | cmp -s "$work/before.json" -; then
      echo 'Temporary S3 statements removed; original TLS-only policy confirmed by readback'
    else
      echo 'Temporary S3 policy cleanup needs follow-up'
      rc=1
    fi
  fi
  exit "$rc"
}
trap cleanup EXIT
deadline=$(date -u -d '25 minutes' +%Y-%m-%dT%H:%M:%SZ)
jq -S --arg role "$role" --arg host "$host_role" --arg instance "$instance_arn" \
  --arg object "$object_arn" --arg user "$session_user" --arg deadline "$deadline" \
  --arg phase "$phase" --arg key "$key" --arg bucket "arn:aws:s3:::$reviewed_bucket" '
  .Statement += [
    {Sid:"EC2Split02FUpload",Effect:"Allow",Principal:{AWS:$role},Action:["s3:PutObject","s3:DeleteObjectVersion"],
     Resource:$object,Condition:{StringEquals:{"aws:userid":$user},DateLessThan:{"aws:CurrentTime":$deadline}}},
    {Sid:"EC2Split02FDownload",Effect:"Allow",Principal:{AWS:$host},Action:"s3:GetObject",
     Resource:$object,Condition:{ArnEquals:{"ec2:SourceInstanceARN":$instance},DateLessThan:{"aws:CurrentTime":$deadline}}}
  ] | if $phase == "rollback" then .Statement += [
    {Sid:"EC2Split02GOwnedVersionReadback",Effect:"Allow",Principal:{AWS:$role},
     Action:"s3:ListBucketVersions",Resource:$bucket,
     Condition:{StringEquals:{"aws:userid":$user,"s3:prefix":$key},DateLessThan:{"aws:CurrentTime":$deadline}}}
  ] else . end' "$work/before.json" > "$work/after.json"
granted=1
if ! put_policy "$work/after.json" >/dev/null 2>&1; then
  echo 'Temporary S3 policy write failed'
  if get_policy | cmp -s "$work/before.json" -; then granted=0; fi
  exit 1
fi
get_policy | cmp -s "$work/after.json" -
hash=$(sha256sum "$bundle" | cut -d' ' -f1)
echo "Transfer bundle sha256=$hash bytes=$(stat -c %s "$bundle")"
version=$("${s3[@]}" put-object "${scope[@]}" --key "$key" --body "$bundle" --if-none-match '*' \
  --server-side-encryption AES256 --query VersionId --output text)
[[ -n "$version" && "$version" != None ]]

{
  printf '#!/usr/bin/env bash\nset -euo pipefail\numask 077\n'
  printf 'instance=%q\nbucket=%q\naccount=%q\nregion=%q\nkey=%q\nsha=%q\nbackend=%q\nfrontend=%q\nhash=%q\nphase=%q\n' \
    "$reviewed_instance" "$reviewed_bucket" "$reviewed_account" "$reviewed_region" "$key" "$reviewed_sha" "$backend" "$frontend" "$hash" "$phase"
  cat <<'REMOTE'
trap 'echo "SSM bundle bootstrap or verification failed"' ERR
mountpoint -q /opt/virtual_room
imdsv2=$(curl --fail --silent --max-time 3 -X PUT -H 'X-aws-ec2-metadata-token-ttl-seconds: 30' http://169.254.169.254/latest/api/token)
test "$(curl --fail --silent --max-time 3 -H "X-aws-ec2-metadata-token: $imdsv2" http://169.254.169.254/latest/meta-data/instance-id)" = "$instance"
unset imdsv2
work=$(mktemp -d /opt/virtual_room/.verified-bundle.XXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
command -v aws >/dev/null || { echo 'AWS CLI missing on test host'; exit 1; }
if ! aws s3api get-object --region "$region" --bucket "$bucket" --key "$key" --expected-bucket-owner "$account" "$work/bundle.tar.gz" >/dev/null 2>&1; then
  echo 'Scoped S3 download failed on test host'
  exit 1
fi
printf '%s  %s\n' "$hash" "$work/bundle.tar.gz" | sha256sum --check --status
echo 'Downloaded S3 bundle matched runner SHA-256'
tar -xzf "$work/bundle.tar.gz" -C "$work"
case "$phase" in
  rollback) bash "$work/ec2-test-ssm-rollback.sh" "$sha" "$backend" "$frontend" "$work" ;;
  first-install) bash "$work/ec2-test-ssm-first-install.sh" "$sha" "$backend" "$frontend" "$work" ;;
  *) exit 1 ;;
esac
REMOTE
} | jq -Rs '{commands:[.],executionTimeout:["900"]}' > "$work/command.json"
command_id=$(aws ssm send-command --document-name AWS-RunShellScript --instance-ids "$reviewed_instance" \
  --parameters "file://$work/command.json" --query Command.CommandId --output text)
echo "SSM command $command_id"
for attempt in {1..120}; do
  status=$(aws ssm get-command-invocation --command-id "$command_id" --instance-id "$reviewed_instance" --query Status --output text 2>/dev/null || true)
  case "$status" in
    Success|Failed|Cancelled|TimedOut) break ;;
  esac
  sleep 8
done
aws ssm get-command-invocation --command-id "$command_id" --instance-id "$reviewed_instance" --query StandardOutputContent --output text |
  grep -E '^(SSM (bundle bootstrap or verification failed|install or regression failed at [a-z_]+|test verification failed with [a-zA-Z]+)|AWS CLI missing on test host|Scoped S3 download failed on test host|Downloaded S3 bundle matched runner SHA-256|Loaded both app images and matched archived config digests|Flyway V1-V7, source checksums and both loopback health checks passed|Both exact development seed accounts removed transactionally|Both removed development seed identities denied login|Private backup restored and compared across 5 tables and Flyway history; temporary database removed; backup bytes=[0-9]+|PostgreSQL and Redis container identities and encrypted data mount preserved|Data container identities and mount preserved|Previous app image absent on first install; image rollback unverified|Baseline verified: Flyway V1-V7 source checksums, two fixtures and 32 available seats|Both candidate containers replaced and healthy; Flyway, fixture and data state preserved|Injected failure after candidate verification|Original loopback health, Flyway, fixture and data state verified|recovery=(rollback|failed)|Rehearsal unexpected result=[0-9]+|Candidate tag already exists before rehearsal|Scope-owned candidate tags removed|((Current|Candidate|Restored) (source=[a-f0-9]{40} backend=sha256:[a-f0-9]{64} frontend=sha256:[a-f0-9]{64}|containers backend=[a-f0-9]{64} frontend=[a-f0-9]{64})))$|^\{"status": "(PASS|FAIL)",' || true
echo "SSM status $status"
test "$status" = Success
