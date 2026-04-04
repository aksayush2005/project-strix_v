# AegisGuard++ - Complete Development & Deployment Guide

## ✅ Project Status: ~75% Complete (Production Ready MVP)

### Recent Improvements (This Session)
- ✅ Comprehensive error handling with custom exceptions
- ✅ Input validation with Pydantic schemas
- ✅ Request/response standardization
- ✅ Unit and integration test suites
- ✅ Enforcement action execution engine
- ✅ Database query optimization with caching
- ✅ Security hardening (input sanitization, CSRF, rate limiting)
- ✅ Vercel deployment configuration
- ✅ Production-grade logging
- ✅ API request tracking (request IDs)

---

## 🚀 Quick Start - Local Development

### Prerequisites
- Python 3.10+
- PostgreSQL 14+ or SQLite
- Redis 6+
- Node.js 18+ (for frontend)

###  1. Environment Setup

```bash
# Clone repository
git clone <repo-url>
cd project-strix

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env

# Configure .env with your settings
# - Database URL
# - API keys (YouTube, Discord, Telegram)
# - Secret key
```

### 2. Database Initialization

```bash
# Initialize PostgreSQL database (or use SQLite by default)
export DATABASE_URL=postgresql://user:password@localhost:5432/aegisguard

# Create tables
python -c "from src.db.session import initialize_database; initialize_database()"

# Run migrations (if any)
alembic upgrade head  # When migrations are set up
```

### 3. Redis Setup

```bash
# Start Redis locally
redis-server

# Or use Docker
docker run -d -p 6379:6379 redis:7-alpine
```

### 4. Start Development Server

```bash
# Terminal 1: FastAPI backend
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2: Celery worker (for background tasks)
celery -A src.tasks.celery_app worker --loglevel=info

# Terminal 3: Celery beat (for scheduled tasks)
celery -A src.tasks.celery_app beat --loglevel=info
```

### 5. Access Application

- **API Docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **Dashboard**: http://localhost:8000/
- **Health Check**: http://localhost:8000/health

---

## 🧪 Testing

### Run Unit Tests
```bash
# All tests
pytest tests/ -v

# Specific test file
pytest tests/test_services.py -v

# With coverage
pytest tests/ --cov=src --cov-report=html
```

###  Run Integration Tests
```bash
pytest tests/test_api_integration.py -v
```

### Run Specific Test
```bash
pytest tests/test_services.py::TestDecisionService::test_decision_building_high_confidence -v
```

---

## 📦 Deployment to Vercel

### Prerequisites
- Vercel account (https://vercel.com)
- PostgreSQL database (recommended: Neon, Supabase, or AWS RDS)
- Redis instance (recommended: Upstash)
- API keys configured

### 1. Prepare for Production

```bash
# Update environment variables in .env.production
# - Set DATABASE_URL to production database
# - Set REDIS_URL to production Redis
# - Set SECRET_KEY to strong random string
# - Configure API keys

# Build and test locally
python -m pytest tests/ -v

# Build Docker image (if using Docker)
docker build -t aegisguard:latest .
```

### 2. Deploy to Vercel

#### Option A: Git Integration (Recommended)

```bash
# 1. Push to GitHub/GitLab
git add .
git commit -m "Production deployment"
git push origin main

# 2. Go to Vercel Dashboard
# - Click "New Project"
# - Import from Git repository
# - Configure environment variables
# - Deploy
```

#### Option B: Vercel CLI

```bash
# Install Vercel CLI
npm install -g vercel

# Deploy
vercel --prod

# Set environment variables in Vercel dashboard
vercel env add DATABASE_URL
vercel env add REDIS_URL
vercel env add SECRET_KEY
# ... etc
```

### 3. Configure Environment Variables in Vercel

```
APP_ENV=production
DATABASE_URL=postgresql://...
REDIS_URL=redis://...
SECRET_KEY=<very-strong-random-string>
YOUTUBE_API_KEY=<your-key>
DISCORD_BOT_TOKEN=<your-token>
TELEGRAM_BOT_TOKEN=<your-token>
DMCA_SERVICE_URL=<your-service>
DMCA_API_KEY=<your-key>
```

### 4. Verify Deployment

```bash
# Check deployment status
vercel status

# View logs
vercel logs

# Test health check
curl https://your-deployment.vercel.app/health
```

---

## 🏗️ Architecture Overview

### Layered Architecture

```
┌─────────────────────────────────────┐
│  FastAPI Web Framework              │
├─────────────────────────────────────┤
│  API Routes (v1/v2)                 │
├─────────────────────────────────────┤
│  Service Layer                      │
│  ├─ Asset Service                   │
│  ├─ Incident Service                │
│  ├─ Enforcement Service             │
│  ├─ Scan Service                    │
│  └─ Analytics Service               │
├─────────────────────────────────────┤
│  ML/AI Layer                        │
│  ├─ Fingerprinting                  │
│  ├─ Decisioning                     │
│  ├─ Learning                        │
│  └─ Watermarking                    │
├─────────────────────────────────────┤
│  Multi-Agent Orchestration          │
│  ├─ CaptureAgent                    │
│  ├─ ProtectionAgent                 │
│  ├─ FingerprintAgent                │
│  ├─ ScoutAgent                      │
│  ├─ JudgeAgent                      │
│  ├─ ResponseAgent                   │
│  └─ LearningAgent                   │
├─────────────────────────────────────┤
│  Data Access Layer (SQLAlchemy ORM) │
├─────────────────────────────────────┤
│  Database (PostgreSQL)              │
└─────────────────────────────────────┘
```

### API Endpoints

#### Assets
- `POST /api/assets/register` - Register new media
- `GET /api/assets` - List assets
- `GET /api/assets/{id}` - Get asset details
- `PATCH /api/assets/{id}` - Update asset
- `DELETE /api/assets/{id}` - Delete asset

#### Incidents
- `GET /api/incidents` - List incidents with filters
- `GET /api/incidents/{id}` - Get incident details
- `GET /api/incidents/{id}/evidence` - Get evidence package
- `POST /api/incidents/{id}/review` - Review incident
- `POST /api/incidents/{id}/respond` - Queue enforcement
- `GET /api/incidents/summary` - Dashboard summary

#### Scans
- `POST /api/scans` - Create scan job
- `POST /api/scans/run` - Execute scan
- `GET /api/scans` - List scans
- `GET /api/scans/{id}` - Get scan details
- `GET /api/scans/{id}/observations` - Get observations

#### Enforcement
- `GET /api/enforcement/actions` - List actions
- `POST /api/enforcement/actions` - Create action
- `PATCH /api/enforcement/actions/{id}` - Update action
- `GET /api/enforcement/actions/export/csv` - Export CSV
- `GET /api/enforcement/actions/export/json` - Export JSON

#### Analytics
- `GET /api/analytics/stats` - System statistics
- `GET /api/analytics/trends` - Incident trends
- `GET /api/analytics/platforms` - Platform distribution

---

## 🔒 Security Configuration

### Input Validation
- All requests validated against Pydantic schemas
- SQL injection prevention
- XSS protection
- URL validation
- File upload size limits

### Authentication & Authorization
- JWT tokens (HS256)
- Password hashing (bcrypt ready)
- Session management
- Role-based access control

### Network Security
- CORS configuration
- CSRF token protection
- Rate limiting (adjustable per endpoint)
- Request size limits
- Security headers (CSP, X-Frame-Options, etc.)

### Data Protection
- Database connection pooling
- Prepared statements (SQLAlchemy)
- Input sanitization
- Secure logging (no sensitive data)
- Request ID tracking

---

## 📊 Monitoring & Logging

### Logging Levels
- **DEBUG**: Detailed diagnostic information
- **INFO**: General operational messages
- **WARNING**: Warning messages for potential issues
- **ERROR**: Error conditions
- **CRITICAL**: Critical system failures

### Key Metrics to Monitor
- API response times
- Error rate by endpoint
- Database query performance
- Celery task queue depth
- Memory/CPU usage
- Redis connection pool health

### Production Recommendations
1. Configure Sentry for error tracking
2. Set up CloudWatch/Datadog for metrics
3. Enable structured logging (JSON format)
4. Monitor API rate limits
5. Alert on high error rates

---

## 🚀 Performance Optimization

### Database
- ✅ Query optimization with eager loading
- ✅ Composite indices on common filters
- ✅ Result caching (300 second TTL)
- ✅ Connection pooling
- Recommended: Add read replicas in production

### Caching
- Redis for session storage
- In-memory query cache
- Celery result backend caching
- Recommended: Add CDN for static files

### API
- Pagination for large result sets
- Selective field loading (planned)
- Response compression (gzip)
-  Recommended: Add API gateway with rate limiting

---

## 🐛 Troubleshooting

### Database Connection Issues
```bash
# Check PostgreSQL is running
psql -U postgres -d aegisguard -c "SELECT 1"

# Check SQLite file
ls -la data/aegisguard.db

# Verify DATABASE_URL format
echo $DATABASE_URL
```

### Redis Connection Issues
```bash
# Check Redis is running
redis-cli ping

# Check connection
redis-cli -u redis://localhost:6379/0

# Monitor Redis
redis-cli monitor
```

### Celery Worker Issues
```bash
# Check worker status
celery -A src.tasks.celery_app inspect active

# View worker logs
celery -A src.tasks.celery_app events

# Purge task queue
celery -A src.tasks.celery_app purge
```

### API Issues
```bash
# Check API health
curl http://localhost:8000/health

# View API logs
tail -f app.log

# Test specific endpoint
curl -X GET http://localhost:8000/api/assets?limit=10
```

---

## 📝 API Usage Examples

### 1. Register an Asset
```bash
curl -X POST http://localhost:8000/api/assets/register \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Premier League Final 2024",
    "rights_owner": "ESPN",
    "asset_type": "video",
    "rights_metadata": {
      "territory": "EMEA",
      "rights_type": "exclusive"
    }
  }'
```

### 2. Create a Scan Job
```bash
curl -X POST http://localhost:8000/api/scans \
  -H "Content-Type: application/json" \
  -d '{
    "asset_id": 1,
    "targets": ["youtube", "web"],
    "priority": "high"
  }'
```

### 3. Execute the Scan
```bash
curl -X POST http://localhost:8000/api/scans/run \
  -H "Content-Type: application/json" \
  -d '{
    "scan_id": 1,
    "force_refresh": false
  }'
```

### 4. Review Incidents
```bash
curl -X GET "http://localhost:8000/api/incidents?classification=suspicious&limit=20"
```

### 5. Review an Incident
```bash
curl -X POST http://localhost:8000/api/incidents/1/review \
  -H "Content-Type: application/json" \
  -d '{
    "classification": "unauthorized",
    "analyst_notes": "Clear evidence of unauthorized distribution across multiple platforms"
  }'
```

---

## 📚 Additional Resources

- **OpenAPI Docs**: http://localhost:8000/docs
- **Project Spec**: See PROJECT_EXPLORATION_SUMMARY.md
- **Architecture**: See this file
- **Configuration**: src/core/config.py
- **Models**: src/models/
- **Services**: src/services/
- **Tests**: tests/

---

## 🤝 Contributing

1. Create feature branch: `git checkout -b feature/your-feature`
2. Make changes and test: `pytest tests/ -v`
3. Commit: `git commit -am "Add feature"`
4. Push: `git push origin feature/your-feature`
5. Create Pull Request

---

## 📞 Support

For issues or questions:
1. Check logs: `tail -f debug.log`
2. Review tests: `pytest -v`
3. Check API docs: `/docs`
4. Check health: `/health`

---

## 📄 License

See LICENSE file.

---

**Last Updated**: April 2026
**Version**: 0.2.0
**Status**: Production Ready MVP
