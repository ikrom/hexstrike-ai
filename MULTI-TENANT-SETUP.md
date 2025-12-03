# HexStrike AI - Multi-Tenant Setup Guide

Complete guide for deploying HexStrike AI as a multi-tenant service where each client gets an isolated container.

## Overview

This setup allows you to:
- ✅ Create isolated containers for each client
- ✅ Dynamically allocate resources (CPU, RAM, ports)
- ✅ Manage client lifecycle (create, start, stop, remove)
- ✅ Monitor resource usage per client
- ✅ Share common resources (wordlists, templates)
- ✅ Auto-cleanup idle containers

## Architecture

```
Your Application/API
        ↓
  Orchestrator (orchestrator.py)
        ↓
    Docker Host
        ├─ hexstrike-client-1 (isolated, 1GB RAM, port 9000)
        ├─ hexstrike-client-2 (isolated, 1GB RAM, port 9001)
        ├─ hexstrike-client-3 (isolated, 1GB RAM, port 9002)
        └─ ... (scale to 50+ on 32GB server)

Shared Volumes (read-only):
    ├─ /wordlists
    └─ /nuclei-templates

Per-Client Volumes:
    ├─ client-1-data
    ├─ client-1-reports
    └─ client-1-logs
```

## Files Created

1. **Dockerfile.debian** - Optimized multi-tenant image (<1GB)
2. **docker-compose.multi-tenant.yml** - Container templates with resource limits
3. **orchestrator.py** - Python script for container management
4. **MULTI-TENANT-SETUP.md** - This guide

## Prerequisites

- Docker 20.10+
- Docker Compose 2.0+
- Python 3.8+ with `docker` package
- 8GB+ RAM recommended (more for many clients)

## Quick Start

### Step 1: Install Python Dependencies

```bash
pip3 install docker
```

### Step 2: Build Base Images

Build the optimized Debian-based images:

```bash
# Build minimal variant (recommended for most clients)
docker-compose -f docker-compose.multi-tenant.yml build hexstrike-template

# Build full variant (for premium clients, optional)
docker-compose -f docker-compose.multi-tenant.yml build hexstrike-template-full
```

**Build time:** 15-30 minutes (one-time)
**Final size:**
- Minimal: ~800MB-1GB
- Full: ~2-3GB

### Step 3: Setup Shared Resources (Optional)

Create shared directories for wordlists and templates:

```bash
# Create shared directories
mkdir -p shared/wordlists shared/nuclei-templates

# Download SecLists wordlists
cd shared/wordlists
git clone --depth 1 https://github.com/danielmiessler/SecLists.git
cd ../..

# Update nuclei templates (done automatically in container)
```

### Step 4: Create Your First Client

```bash
# Create a client container
./orchestrator.py create --client-id=client1 --plan=minimal --name="Acme Corp"
```

Output:
```json
{
  "status": "created",
  "client_id": "client1",
  "plan": "minimal",
  "port": 9000,
  "url": "http://localhost:9000",
  "health_url": "http://localhost:9000/health"
}
```

### Step 5: Test the Client Container

```bash
# Check health
curl http://localhost:9000/health

# Test intelligence API
curl -X POST http://localhost:9000/api/intelligence/analyze-target \
  -H "Content-Type: application/json" \
  -d '{"target": "scanme.nmap.org", "analysis_type": "quick"}'
```

## Container Management

### Create Client Container

```bash
# Minimal plan (1 CPU, 1GB RAM)
./orchestrator.py create --client-id=client1 --plan=minimal --name="Client Name"

# Full plan (2 CPU, 2GB RAM)
./orchestrator.py create --client-id=client2 --plan=full --name="Premium Client"
```

### List All Clients

```bash
# List running clients
./orchestrator.py list

# List all clients (including stopped)
./orchestrator.py list --all

# Output as JSON
./orchestrator.py list --json
```

Output:
```
Container ID    Client ID            Plan       Status       Port     Uptime          CPU%     Memory
================================================================================================================================
abc123def456    client1              minimal    running      9000     2h 15m          12.5%    450/1024MB
xyz789uvw012    client2              full       running      9001     1h 30m          8.2%     780/2048MB
```

### Get Client Info

```bash
./orchestrator.py get --client-id=client1
```

### Start/Stop/Restart Client

```bash
# Stop client
./orchestrator.py stop --client-id=client1

# Start client
./orchestrator.py start --client-id=client1

# Restart client
./orchestrator.py restart --client-id=client1
```

### View Client Logs

```bash
# View last 100 lines
./orchestrator.py logs --client-id=client1

# View last 50 lines
./orchestrator.py logs --client-id=client1 --tail=50

# Follow logs (real-time)
./orchestrator.py logs --client-id=client1 --follow
```

### Remove Client

```bash
# Remove container (keep data volumes)
./orchestrator.py remove --client-id=client1

# Remove container AND data volumes
./orchestrator.py remove --client-id=client1 --remove-volumes
```

### Cleanup Idle Containers

```bash
# Remove containers idle for 24+ hours
./orchestrator.py cleanup --idle-hours=24

# Remove containers idle for 48+ hours
./orchestrator.py cleanup --idle-hours=48
```

## Resource Planning

### Server Capacity

| Server RAM | Minimal Plan | Full Plan |
|------------|--------------|-----------|
| 8GB        | 10-15 clients | 3-4 clients |
| 16GB       | 20-30 clients | 6-8 clients |
| 32GB       | 40-60 clients | 12-16 clients |
| 64GB       | 80-120 clients | 25-32 clients |

### Resource Limits per Container

**Minimal Plan:**
- CPU: 1.0 core max, 0.25 core reserved
- RAM: 1GB max, 256MB reserved
- Disk: ~800MB image + client data
- Capabilities: NET_RAW, NET_ADMIN

**Full Plan:**
- CPU: 2.0 cores max, 0.5 core reserved
- RAM: 2GB max, 512MB reserved
- Disk: ~2GB image + client data
- Capabilities: NET_RAW, NET_ADMIN, SYS_PTRACE

### Port Allocation

- Base port: 8888 (internal)
- Client ports: 9000-9999 (dynamic allocation)
- Automatically finds available port for new clients

## Integration with Your Application

### Python Example

```python
from orchestrator import HexStrikeOrchestrator

# Initialize orchestrator
orch = HexStrikeOrchestrator()

# Create container when user signs up
result = orch.create_client(
    client_id="user123",
    plan="minimal",
    client_name="John Doe"
)

if result["status"] == "created":
    print(f"Container URL: {result['url']}")
    print(f"Port: {result['port']}")

# List all active clients
clients = orch.list_clients()
for client in clients:
    print(f"{client['client_id']}: {client['status']} on port {client['port']}")

# Stop client when session ends
orch.stop_client("user123")

# Remove client when account deleted
orch.remove_client("user123", remove_volumes=True)
```

### REST API Wrapper Example

```python
from flask import Flask, jsonify, request
from orchestrator import HexStrikeOrchestrator

app = Flask(__name__)
orch = HexStrikeOrchestrator()

@app.route('/api/clients', methods=['POST'])
def create_client():
    data = request.json
    result = orch.create_client(
        client_id=data['client_id'],
        plan=data.get('plan', 'minimal'),
        client_name=data.get('name')
    )
    return jsonify(result)

@app.route('/api/clients', methods=['GET'])
def list_clients():
    clients = orch.list_clients()
    return jsonify(clients)

@app.route('/api/clients/<client_id>', methods=['DELETE'])
def remove_client(client_id):
    result = orch.remove_client(client_id, remove_volumes=True)
    return jsonify(result)

if __name__ == '__main__':
    app.run(port=5000)
```

## Monitoring

### Docker Stats

```bash
# Monitor all containers
docker stats

# Monitor specific client
docker stats hexstrike-client-client1
```

### Orchestrator Stats

```bash
# List with resource usage
./orchestrator.py list
```

### Health Checks

All containers expose health endpoint:
```bash
curl http://localhost:{PORT}/health
```

## Security Considerations

### Container Isolation

- ✅ Each client in separate container
- ✅ Network isolation via Docker bridge
- ✅ No container privileges (`no-new-privileges:true`)
- ✅ Minimal capabilities (only NET_RAW, NET_ADMIN)
- ✅ Separate data volumes per client

### Additional Security

1. **Add authentication** to HexStrike API (modify hexstrike_server.py)
2. **Use TLS** with Nginx reverse proxy
3. **Implement rate limiting** per client
4. **Monitor resource usage** to prevent abuse
5. **Rotate API keys** regularly
6. **Use firewall rules** to restrict container network access

### Example Nginx Config

```nginx
upstream hexstrike_backends {
    server localhost:9000;  # client1
    server localhost:9001;  # client2
    # ... dynamically generated
}

server {
    listen 443 ssl;
    server_name hexstrike.yourdomain.com;

    ssl_certificate /etc/nginx/ssl/cert.pem;
    ssl_certificate_key /etc/nginx/ssl/key.pem;

    location /api/client1/ {
        proxy_pass http://localhost:9000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /api/client2/ {
        proxy_pass http://localhost:9001/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

## Troubleshooting

### Container Won't Start

```bash
# Check logs
./orchestrator.py logs --client-id=client1

# Check Docker logs
docker logs hexstrike-client-client1

# Verify image exists
docker images | grep hexstrike-ai
```

### Port Already in Use

The orchestrator automatically finds available ports. If you see port conflicts:
```bash
# Check what's using the port
lsof -i :9000

# Manually specify different port range in orchestrator.py
# Edit: self.port_range = (10000, 10999)
```

### Out of Memory

```bash
# Check resource usage
docker stats

# Reduce number of containers or upgrade server RAM
# Or use swap (not recommended for production)
```

### Image Build Fails

```bash
# Build with verbose output
docker-compose -f docker-compose.multi-tenant.yml build --no-cache --progress=plain hexstrike-template

# Check specific errors and install missing dependencies
```

## Maintenance

### Update Images

```bash
# Rebuild images with latest code
docker-compose -f docker-compose.multi-tenant.yml build --no-cache hexstrike-template

# Restart all clients (or gradually rolling restart)
./orchestrator.py list --json | jq -r '.[].client_id' | while read client_id; do
    ./orchestrator.py restart --client-id=$client_id
    sleep 5
done
```

### Backup Client Data

```bash
# Backup specific client
docker run --rm \
    -v client-client1-data:/data \
    -v client-client1-reports:/reports \
    -v $(pwd)/backups:/backup \
    busybox tar czf /backup/client1-backup-$(date +%Y%m%d).tar.gz /data /reports

# Restore from backup
docker run --rm \
    -v client-client1-data:/data \
    -v client-client1-reports:/reports \
    -v $(pwd)/backups:/backup \
    busybox tar xzf /backup/client1-backup-20250102.tar.gz
```

### Database Integration

For production, consider storing client metadata in database:

```sql
CREATE TABLE clients (
    client_id VARCHAR(255) PRIMARY KEY,
    client_name VARCHAR(255),
    plan VARCHAR(50),
    container_name VARCHAR(255),
    port INT,
    status VARCHAR(50),
    created_at TIMESTAMP,
    last_active TIMESTAMP
);
```

## Advanced Features

### Auto-scaling with Docker Swarm

```yaml
# docker-swarm.yml
version: '3.8'
services:
  hexstrike:
    image: hexstrike-ai:multi-tenant-minimal
    deploy:
      replicas: 10
      resources:
        limits:
          cpus: '1'
          memory: 1G
```

### Kubernetes Deployment

Convert to Kubernetes for production-scale deployment (50+ concurrent clients).

## Next Steps

1. ✅ Build base images
2. ✅ Test single client creation
3. ✅ Integrate orchestrator with your app
4. ✅ Setup monitoring (Prometheus, Grafana)
5. ✅ Implement authentication
6. ✅ Deploy reverse proxy (Nginx)
7. ✅ Setup automated backups
8. ✅ Configure log aggregation
9. ✅ Load testing
10. ✅ Production deployment

## Support

For issues or questions:
- Check logs: `./orchestrator.py logs --client-id=CLIENT_ID`
- Review Docker logs: `docker logs hexstrike-client-CLIENT_ID`
- Monitor resources: `docker stats`
- Check health: `curl http://localhost:PORT/health`

## License

Same as HexStrike AI main project.
