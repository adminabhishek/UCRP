# UCRP Backend Operations Runbook

## 1. Secret Rotation
### JWT Secret
1. Generate a new secret:
```powershell
python .\scripts\generate_jwt_secret.py
```
2. Update `JWT_SECRET_KEY` in your secret manager and deployment environment.
3. Restart the application.

### MongoDB Credentials
1. Rotate database user password in MongoDB Atlas.
2. Update `MONGODB_URL` in secret manager.
3. Restart backend and verify `/ready`.

## 2. Backups
### Create Backup
```powershell
.\scripts\backup_mongo.ps1
```

### Restore Backup
```powershell
.\scripts\restore_mongo.ps1 -BackupPath .\backups\YYYYMMDD_HHMMSS -DropFirst
```

### Suggested Schedule
- Daily full backup.
- Keep at least 14 days of backups.
- Test restore weekly in a staging database.

## 3. Deployment
### Build and Run
```powershell
docker compose -f docker-compose.prod.yml up -d --build
```

### Validate
```powershell
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/ready
curl http://127.0.0.1:8000/metrics
```

## 4. Monitoring
- Application emits JSON logs to stdout.
- `/metrics` exposes Prometheus metrics.
- Add alerting for:
  - HTTP 5xx rate
  - High p95 latency
  - `/ready` failures

## 5. CI/CD
The GitHub workflow validates:
- lint (`ruff`)
- typing (`mypy`)
- tests (`pytest`)
- SAST (`bandit`)
- dependency vulnerabilities (`pip-audit`)
