# AegisGuard++ Quick Reference Card

## 🚀 Quick Start

### Setup (5 minutes)
```bash
git clone <repo>
cd project-strix
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -c "from src.db.session import initialize_database; initialize_database()"
```

### Run Locally (3 terminals)
```bash
# Terminal 1: API Server
uvicorn src.main:app --reload

# Terminal 2: Background Worker
celery -A src.tasks.celery_app worker --loglevel=info

# Terminal 3: Task Scheduler
celery -A src.tasks.celery_app beat --loglevel=info
```

### Access
- **Docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **Health**: http://localhost:8000/health

---

## 🧪 Testing

```bash
# All tests
pytest tests/ -v

# Coverage
pytest tests/ --cov=src --cov-report=html

# Specific test
pytest tests/test_services.py::TestDecisionService -v

# With markers
pytest -m "not slow" -v
```

---

## 📦 Deployment

### Vercel (1-click)
```bash
vercel --prod
```

### Environment Setup
```env
DATABASE_URL=postgresql://...
REDIS_URL=redis://...
SECRET_KEY=<random-string>
YOUTUBE_API_KEY=<key>
```

### Verify
```bash
curl https://<deployment>/health
```

---

## 📚 File Structure

```
src/
  ├─ main.py              # FastAPI app entry point
  ├─ core/
  │  ├─ config.py        # Settings
  │  ├─ exceptions.py    # Error handling
  │  └─ security.py      # Security utilities
  ├─ api/
  │  ├─ main.py          # Route includes
  │  ├─ routes/          # API endpoints
  │  └─ deps.py          # Dependencies
  ├─ services/
  │  ├─ asset_service.py
  │  ├─ incident_service.py
  │  ├─ enforcement_executor.py
  │  ├─ ml/              # ML services
  │  └─ platforms/       # Platform connectors
  ├─ models/             # SQLAlchemy ORM models
  ├─ schemas/
  │  ├─ validation.py    # Pydantic schemas
  │  └─ *.py             # Domain schemas
  ├─ db/
  │  ├─ session.py       # Database connection
  │  └─ query_optimizer.py  # Query optimization
  └─ tasks/              # Celery tasks

tests/
  ├─ test_services.py    # Unit tests
  └─ test_api_integration.py  # Integration tests

docs/
  ├─ DEPLOYMENT_GUIDE.md
  └─ IMPLEMENTATION_SUMMARY.md
```

---

## 🔑 Key Endpoints

### Assets
- `POST /api/assets/register` - Register asset
- `GET /api/assets` - List assets
- `GET /api/assets/{id}` - Get asset

### Incidents
- `GET /api/incidents` - List with filters
- `GET /api/incidents/{id}` - Get details
- `POST /api/incidents/{id}/review` - Review
- `POST /api/incidents/{id}/respond` - Enforce

### Scans
- `POST /api/scans` - Create scan
- `POST /api/scans/run` - Execute scan
- `GET /api/scans` - List scans

### Enforcement
- `GET /api/enforcement/actions` - List actions
- `POST /api/enforcement/actions` - Create action

### Analytics
- `GET /api/analytics/stats` - System stats
- `GET /analytics/trends` - Incident trends

---

## 🐛 Debugging

### API
```bash
# Check endpoint
curl http://localhost:8000/api/assets -H "Authorization: Bearer $TOKEN"

# Check health
curl http://localhost:8000/health

# View logs
tail -f debug.log
```

### Database
```bash
# Test connection
psql -U postgres -d aegisguard -c "SELECT 1"

# Check SQLite
ls -la data/aegisguard.db
```

### Redis
```bash
# Check connection
redis-cli ping

# Monitor
redis-cli monitor

# Check keys
redis-cli keys "*"
```

### Celery
```bash
# Check workers
celery -A src.tasks.celery_app inspect active

# View queue
celery -A src.tasks.celery_app inspect reserved

# Purge queue
celery -A src.tasks.celery_app purge
```

---

## 🔒 Security Checklist

- [ ] Change SECRET_KEY in production
- [ ] Set strong database password
- [ ] Enable HTTPS/TLS
- [ ] Configure CORS origins
- [ ] Set up API rate limiting
- [ ] Enable database encryption
- [ ] Configure firewall rules
- [ ] Set up monitoring
- [ ] Enable audit logging
- [ ] Regular security audits

---

## 📊 Monitoring

### Key Metrics
- API response time (< 500ms target)
- Error rate (< 1% target)
- Database query time (< 100ms target)
- Worker queue depth (< 100 target)
- Redis memory usage (< 1GB target)
- CPU usage (< 70% target)

### Log Levels
- **DEBUG**: Development details
- **INFO**: Operational messages
- **WARNING**: Potential issues
- **ERROR**: Failed operations
- **CRITICAL**: System failures

---

## 🔄 Common Tasks

### Register Asset
```bash
curl -X POST http://localhost:8000/api/assets/register \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "title": "Match Video",
    "rights_owner": "ESPN",
    "asset_type": "video"
  }'
```

### Create Scan
```bash
curl -X POST http://localhost:8000/api/scans \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "asset_id": 1,
    "targets": ["youtube", "web"],
    "priority": "high"
  }'
```

### Review Incident
```bash
curl -X POST http://localhost:8000/api/incidents/1/review \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "classification": "unauthorized",
    "analyst_notes": "Clear evidence of misuse"
  }'
```

---

## 🚨 Troubleshooting

| Issue | Solution |
|-------|----------|
| 401 Unauthorized | Check auth token, login first |
| 422 Validation Error | Check request schema against docs |
| 500 Internal Error | Check logs, verify DB connection |
| 429 Rate Limit | Wait before retrying |
| Connection Timeout | Check database/Redis connection |
| Worker not processing | Check Celery broker connection |

---

## 📄 Version History

- **v0.2.0** (Current) - Production-ready MVP
- **v0.1.0** - Initial prototype
- **v0.0.1** - Architecture design

---

## 📞 Support Resources

- **API Docs**: `/docs`
- **Issue Tracker**: GitHub Issues
- **Docs**: See `DEPLOYMENT_GUIDE.md`
- **Examples**: See `tests/` for usage patterns

---

**Last Updated**: April 2026
**Status**: Production Ready
**Maintainer**: Development Team
