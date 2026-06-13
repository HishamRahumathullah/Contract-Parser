# Deployment Runbook

## Phase 1: Oracle Cloud Free Tier (Primary)
- Instance: VM.Standard.A1.Flex (4 OCPU, 24GB RAM)
- OS: Ubuntu 22.04
- Install Docker & Docker Compose.
- Clone repository, populate `.env`.
- Run: `docker-compose up -d`.

### Keep-alive
To prevent Oracle aggressive idle reclamation, setup cron:
```bash
0 */6 * * * /opt/keepalive.sh
```

## Hetzner Migration (Fallback)
If Oracle account is terminated:
1. Provision Hetzner CX11.
2. Install Docker.
3. Fetch daily backup from Cloudflare R2: `aws s3 cp s3://contract-parser-backups/latest .`
4. Restore DB and start `docker-compose up -d`.
5. Update DNS.
RTO: ~2 hours.
