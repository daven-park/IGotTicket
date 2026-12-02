# GCP VM placement candidate

Candidate based on integrated eab16d26. AWS remains the recorded operating baseline. Intended project igotticket-516502, display name IGotTicket, supplied organization hopsagents-org. Account state is unverified.

| Requirement | Offline acceptance |
| --- | --- |
| PLACE-01 | refs/heads/develop selects test and refs/heads/main selects production. Reject tags, other branches and unknown service roles. Binding selects the host, configuration directory and Terraform root together. |
| PLACE-02 | Each root owns a distinct GCS bucket, VPC, nonoverlapping subnet and three private VMs. Each VM uses its own environment and role identity. No public VM address, startup deployment, secret value or shared state. |
| PLACE-03 | Render one Compose project per host. Only core hosts frontend and Caddy. Independent catalog and game receive separate runtime files. The edge denies the private bridge and forwards the integrated exact routes with verified TLS. |
| PLACE-04 | Offline checks can run without a cloud identity. No deploy or provisioning workflow runs on these branch mappings. |
