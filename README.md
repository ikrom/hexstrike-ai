# HexStrike AI - Multi-Tenant Docker Deployment

🚀 Production-ready, multi-tenant Docker deployment for [HexStrike AI](https://github.com/0x4m4/hexstrike-ai) penetration testing framework.

## Overview

This repository provides an **optimized multi-tenant Docker deployment** for HexStrike AI, enabling you to:

- ✅ Run isolated HexStrike instances for multiple clients
- ✅ Dynamically scale to 50+ concurrent users on a single server
- ✅ Manage container lifecycle with a simple CLI
- ✅ Deploy with minimal resource footprint (<1GB per client)
- ✅ Preserve all LLM/AI features from the original HexStrike

## Features

- **Multi-Tenant Architecture** - Each client gets an isolated container
- **Resource Management** - CPU/RAM limits and dynamic port allocation
- **Optimized Build** - Multi-stage Dockerfile (<1GB minimal, 2-3GB full)
- **Modern Security Tools** - Includes 80+ tools (nmap, nuclei, subfinder, rustscan, etc.)
- **Container Orchestration** - Python CLI for managing client containers
- **LLM Integration** - Full AI-powered decision-making preserved
- **Production Ready** - Health checks, auto-restart, logging, monitoring

## Quick Start

### Prerequisites

- Docker 20.10+
- Docker Compose 2.0+
- Python 3.8+ with `docker` package
- 8GB+ RAM (more for multiple clients)

### 1. Clone and Setup

```bash
# Clone this repository
git clone https://github.com/yourusername/hexstrike-ai.git
cd hexstrike-ai

# Install orchestrator dependencies
pip3 install docker

# Copy environment template
cp .env.example .env
# Edit .env and add your OPENROUTER_API_KEY
```

### 2. Build Docker Image

```bash
# Build minimal variant (recommended for most users)
docker-compose -f docker-compose.multi-tenant.yml build hexstrike-template

# Or build full variant (with 150+ tools)
docker-compose -f docker-compose.multi-tenant.yml build hexstrike-template-full
```

**Build time:** 15-30 minutes (one-time)
**Image size:** ~800MB (minimal) or ~2-3GB (full)

### 3. Create Your First Client

```bash
# Make orchestrator executable
chmod +x orchestrator.py

# Create a client container
./orchestrator.py create --client-id=demo --plan=minimal --name="Demo Client"
```

**Output:**
```json
{
  "status": "created",
  "client_id": "demo",
  "port": 9000,
  "url": "http://localhost:9000",
  "health_url": "http://localhost:9000/health"
}
```

### 4. Test Your Deployment

```bash
# Health check
curl http://localhost:9000/health

# Test AI-powered target analysis
curl -X POST http://localhost:9000/api/intelligence/analyze-target \
  -H "Content-Type: application/json" \
  -d '{
    "target": "scanme.nmap.org",
    "analysis_type": "quick"
  }'
```

## Container Management

### List All Clients

```bash
./orchestrator.py list

# Output:
# Container ID    Client ID     Plan      Status    Port    Uptime    CPU%    Memory
# abc123def456    demo          minimal   running   9000    2h 15m    12.5%   450/1024MB
```

### Manage Clients

```bash
# Get client details
./orchestrator.py get --client-id=demo

# Stop client
./orchestrator.py stop --client-id=demo

# Start client
./orchestrator.py start --client-id=demo

# Restart client
./orchestrator.py restart --client-id=demo

# View logs
./orchestrator.py logs --client-id=demo --tail=100

# Remove client (keep data)
./orchestrator.py remove --client-id=demo

# Remove client and data
./orchestrator.py remove --client-id=demo --remove-volumes
```

### Cleanup

```bash
# Remove containers idle for 24+ hours
./orchestrator.py cleanup --idle-hours=24
```

## Server Capacity

| Server RAM | Minimal Plan Clients | Full Plan Clients |
|------------|---------------------|-------------------|
| 8GB        | 10-15               | 3-4               |
| 16GB       | 20-30               | 6-8               |
| 32GB       | 40-60               | 12-16             |
| 64GB       | 80-120              | 25-32             |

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
    ├─ /wordlists (common resources)
    └─ /nuclei-templates

Per-Client Volumes (writable):
    ├─ client-{id}-data
    ├─ client-{id}-reports
    └─ client-{id}-logs
```

## Configuration

### Resource Limits

**Minimal Plan (default):**
- CPU: 1.0 core max, 0.25 core reserved
- RAM: 1GB max, 256MB reserved
- Tools: ~45 essential security tools
- Best for: Most users, standard scans

**Full Plan (premium):**
- CPU: 2.0 cores max, 0.5 core reserved
- RAM: 2GB max, 512MB reserved
- Tools: 150+ comprehensive security tools
- Best for: Advanced users, complex assessments

### Environment Variables

See `.env.example` for all configuration options. Key variables:

```bash
# LLM API Keys (required for AI features)
OPENROUTER_API_KEY=sk-or-v1-your-key-here

# Server configuration
HEXSTRIKE_PORT=8888
HEXSTRIKE_HOST=0.0.0.0

# LLM settings
LLM_PROVIDER_PRIORITY=openrouter,deepseek,chimera
LLM_MAX_TOKENS=8000
```

## Integration Example

### Python

```python
from orchestrator import HexStrikeOrchestrator

# Initialize
orch = HexStrikeOrchestrator()

# Create container when user signs up
result = orch.create_client(
    client_id="user123",
    plan="minimal",
    client_name="John Doe"
)

print(f"Container URL: {result['url']}")

# Use the container
import requests
response = requests.post(
    f"{result['url']}/api/intelligence/analyze-target",
    json={"target": "example.com", "analysis_type": "quick"}
)

# Stop when done
orch.stop_client("user123")
```

### REST API Wrapper

See `docs/` for examples of wrapping the orchestrator in a REST API for your application.

## Documentation

- **[MULTI-TENANT-SETUP.md](MULTI-TENANT-SETUP.md)** - Complete setup guide
- **[QUICKSTART-MULTITENANT.md](QUICKSTART-MULTITENANT.md)** - Quick reference
- **[DOCKERFILE-COMPARISON.md](DOCKERFILE-COMPARISON.md)** - Technical details

## Tools Included

### Minimal Plan (~45 tools)
- **Network:** nmap, netcat, dnsutils
- **Web:** gobuster, dirb, dirsearch, whatweb, wafw00f
- **Exploitation:** hydra, john, medusa, hashcat
- **Debugging:** gdb, binwalk, strace, ltrace
- **Modern:** rustscan, feroxbuster, subfinder, nuclei, httpx, ffuf

### Full Plan (150+ tools)
- All minimal tools PLUS:
- **Advanced scanning:** masscan, fierce, dnsenum, smbmap
- **Web testing:** sqlmap, nikto, wpscan, wfuzz, commix
- **Binary analysis:** radare2, ghidra (via API)
- **Forensics:** foremost, scalpel, steghide, exiftool
- **Cloud security:** prowler, scout-suite, checkov, terrascan
- **CTF tools:** volatility3, john, hashcat, and more

## LLM/AI Features

All AI-powered features from original HexStrike are **fully preserved**:

- ✅ Intelligent tool selection
- ✅ Smart scanning workflows
- ✅ Vulnerability analysis
- ✅ Exploit generation
- ✅ Bug bounty automation
- ✅ CTF challenge solving

Just provide `OPENROUTER_API_KEY` in your `.env` file!

## Security Considerations

### Container Isolation

- ✅ Each client in separate container
- ✅ Network isolation via Docker bridge
- ✅ No container privileges
- ✅ Minimal capabilities (NET_RAW, NET_ADMIN only)
- ✅ Separate data volumes per client

### Production Deployment

1. **Add authentication** to HexStrike API
2. **Use TLS** with reverse proxy (Nginx)
3. **Implement rate limiting** per client
4. **Monitor resource usage**
5. **Rotate API keys** regularly
6. **Use firewall rules** to restrict access

## Troubleshooting

### Container Won't Start

```bash
# Check logs
./orchestrator.py logs --client-id=CLIENT_ID

# Verify image exists
docker images | grep hexstrike-ai

# Check Docker logs
docker logs hexstrike-client-CLIENT_ID
```

### Build Fails

```bash
# Build with verbose output
docker-compose -f docker-compose.multi-tenant.yml build --no-cache --progress=plain hexstrike-template
```

### Out of Memory

```bash
# Check resource usage
docker stats

# Reduce number of containers or upgrade server RAM
```

## Maintenance

### Update Images

```bash
# Rebuild with latest code
docker-compose -f docker-compose.multi-tenant.yml build --no-cache hexstrike-template

# Restart all clients (gradually)
./orchestrator.py list --json | jq -r '.[].client_id' | while read id; do
    ./orchestrator.py restart --client-id=$id
    sleep 5
done
```

### Backup Client Data

```bash
docker run --rm \
    -v client-CLIENT_ID-data:/data \
    -v client-CLIENT_ID-reports:/reports \
    -v $(pwd)/backups:/backup \
    busybox tar czf /backup/client-backup-$(date +%Y%m%d).tar.gz /data /reports
```

## Contributing

Contributions are welcome! This repository focuses on multi-tenant Docker deployment.

For HexStrike core features, contribute to the [main HexStrike AI repository](https://github.com/0x4m4/hexstrike-ai).

## License

This deployment configuration is provided as-is. HexStrike AI core is subject to its own license.

## Acknowledgments

- **HexStrike AI** - Original penetration testing framework
- **Docker** - Containerization platform
- **FastMCP** - Model Context Protocol implementation

## Support

- **Issues:** [GitHub Issues](https://github.com/yourusername/hexstrike-ai/issues)
- **Documentation:** See `docs/` folder
- **Original HexStrike:** [0x4m4/hexstrike-ai](https://github.com/0x4m4/hexstrike-ai)

---

**Made with ❤️ for the security community**

Deploy HexStrike AI at scale with confidence! 🚀
