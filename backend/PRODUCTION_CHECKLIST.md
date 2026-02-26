# UCRP Backend Production Checklist

## Security
- Rotate `JWT_SECRET_KEY` and MongoDB credentials before deployment.
- Set `ENVIRONMENT=production` and `DEBUG=false`.
- Set strict `ALLOWED_ORIGINS` and `TRUSTED_HOSTS` for production domains.
- Ensure HTTPS termination is enabled at load balancer/reverse proxy.
- Configure `MAIL_*` only through secret manager.

## Runtime
- Run with multiple workers behind a process supervisor/container orchestrator.
- Enable centralized log collection for JSON logs.
- Monitor `/health` and application error rate.
- Configure periodic MongoDB backups and restore drills.

## Data and Auth
- Confirm MongoDB indexes are created at startup.
- Validate refresh-token rotation and revocation behavior.
- Verify role-based access controls in staging.

## CI/CD
- Require CI success on every merge (ruff, mypy, pytest).
- Scan dependencies regularly (`pip-audit` recommended).
- Deploy first to staging, run smoke tests, then promote to production.

## Post-Deploy Validation
- Check `/health` returns 200.
- Check `/openapi.json` disabled in production.
- Test register/login/refresh/logout flow.
- Test complaint submission and list endpoints.
