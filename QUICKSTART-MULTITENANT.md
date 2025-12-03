# HexStrike AI Multi-Tenant - Quick Start

Ultra-fast setup guide for multi-tenant deployment.

## 1. Install Dependencies (1 minute)

```bash
# Install Python Docker SDK
pip3 install docker
```

## 2. Build Images (15-30 minutes, one-time)

```bash
# Build minimal variant (recommended)
docker-compose -f docker-compose.multi-tenant.yml build hexstrike-template

# Expected output: "hexstrike-ai:multi-tenant-minimal" image created
# Image size: ~800MB-1GB
```

## 3. Create First Client (10 seconds)

```bash
# Make orchestrator executable
chmod +x orchestrator.py

# Create client
./orchestrator.py create --client-id=demo --plan=minimal --name="Demo Client"

# Expected output:
# {
#   "status": "created",
#   "port": 9000,
#   "url": "http://localhost:9000"
# }
```

## 4. Test Client (5 seconds)

```bash
# Health check
curl http://localhost:9000/health

# Expected: {"status": "healthy", "tools": [...]}

# Test scan
curl -X POST http://localhost:9000/api/intelligence/analyze-target \
  -H "Content-Type: application/json" \
  -d '{"target": "scanme.nmap.org", "analysis_type": "quick"}'
```

## 5. Manage Clients

```bash
# List all clients
./orchestrator.py list

# Get client details
./orchestrator.py get --client-id=demo

# View logs
./orchestrator.py logs --client-id=demo --tail=50

# Stop client
./orchestrator.py stop --client-id=demo

# Start client
./orchestrator.py start --client-id=demo

# Remove client
./orchestrator.py remove --client-id=demo --remove-volumes
```

## Common Commands

```bash
# Create multiple clients
./orchestrator.py create --client-id=client1 --plan=minimal --name="Client 1"
./orchestrator.py create --client-id=client2 --plan=minimal --name="Client 2"
./orchestrator.py create --client-id=premium --plan=full --name="Premium Client"

# Monitor resources
docker stats

# List all HexStrike containers
./orchestrator.py list

# Cleanup idle containers (older than 24h)
./orchestrator.py cleanup --idle-hours=24
```

## Integration Example (Python)

```python
from orchestrator import HexStrikeOrchestrator
import requests

# Initialize
orch = HexStrikeOrchestrator()

# Create container for new user
result = orch.create_client(
    client_id="user123",
    plan="minimal",
    client_name="John Doe"
)

if result["status"] == "created":
    # Use the container
    response = requests.post(
        f"{result['url']}/api/intelligence/analyze-target",
        json={"target": "example.com", "analysis_type": "quick"}
    )
    print(response.json())

    # Stop when done
    orch.stop_client("user123")
```

## Resource Limits

| Plan    | CPU | RAM | Disk | Max Clients (32GB server) |
|---------|-----|-----|------|---------------------------|
| Minimal | 1   | 1GB | 1GB  | 40-60                     |
| Full    | 2   | 2GB | 3GB  | 12-16                     |

## Troubleshooting

```bash
# Container won't start?
./orchestrator.py logs --client-id=CLIENT_ID

# Out of ports?
# Edit orchestrator.py: self.port_range = (10000, 10999)

# Image not found?
docker images | grep hexstrike-ai
# If missing, rebuild: docker-compose -f docker-compose.multi-tenant.yml build hexstrike-template

# Container health failing?
docker exec hexstrike-client-CLIENT_ID curl localhost:8888/health
```

## Files Overview

- `Dockerfile.debian` - Optimized multi-tenant image
- `docker-compose.multi-tenant.yml` - Container templates
- `orchestrator.py` - Container management CLI
- `MULTI-TENANT-SETUP.md` - Complete guide
- `QUICKSTART-MULTITENANT.md` - This file

## Next Steps

1. ✅ Build production images
2. ✅ Setup monitoring (docker stats, Prometheus)
3. ✅ Add authentication to HexStrike API
4. ✅ Deploy reverse proxy (Nginx)
5. ✅ Integrate with your application
6. ✅ Setup automated backups
7. ✅ Production deployment

Done! 🚀
