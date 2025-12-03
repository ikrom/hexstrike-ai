#!/usr/bin/env python3
"""
HexStrike AI - Multi-Tenant Container Orchestrator
Manages dynamic client container lifecycle: create, start, stop, remove
"""

import argparse
import docker
import json
import sys
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import subprocess
import random

class HexStrikeOrchestrator:
    """Orchestrator for managing multi-tenant HexStrike containers"""

    def __init__(self):
        try:
            self.client = docker.from_env()
            self.compose_file = "docker-compose.multi-tenant.yml"
            self.network_name = "hexstrike-network"
            self.base_port = 8888
            self.port_range = (9000, 9999)  # Port range for client containers
        except docker.errors.DockerException as e:
            print(f"❌ Error connecting to Docker: {e}")
            sys.exit(1)

    def _get_available_port(self) -> int:
        """Find an available port for new client container"""
        used_ports = set()

        # Get all HexStrike containers
        containers = self.client.containers.list(
            filters={"label": "hexstrike.tenant=true"}
        )

        for container in containers:
            if container.ports.get('8888/tcp'):
                for port_binding in container.ports['8888/tcp']:
                    used_ports.add(int(port_binding['HostPort']))

        # Find available port
        for port in range(self.port_range[0], self.port_range[1]):
            if port not in used_ports:
                return port

        raise Exception("No available ports in range")

    def create_client(self, client_id: str, plan: str = "minimal",
                     client_name: Optional[str] = None,
                     custom_env: Optional[Dict] = None) -> Dict:
        """
        Create a new client container

        Args:
            client_id: Unique client identifier
            plan: Service plan (minimal or full)
            client_name: Human-readable client name
            custom_env: Custom environment variables

        Returns:
            Dict with container info
        """
        container_name = f"hexstrike-client-{client_id}"

        # Check if container already exists
        try:
            existing = self.client.containers.get(container_name)
            return {
                "status": "exists",
                "message": f"Container {container_name} already exists",
                "container_id": existing.short_id,
                "state": existing.status
            }
        except docker.errors.NotFound:
            pass

        # Get available port
        try:
            host_port = self._get_available_port()
        except Exception as e:
            return {"status": "error", "message": str(e)}

        # Select image based on plan
        if plan == "full":
            image = "hexstrike-ai:multi-tenant-full"
            cpu_limit = 2.0
            mem_limit = "2g"
            cpu_reservation = 0.5
            mem_reservation = "512m"
            caps = ["NET_RAW", "NET_ADMIN", "SYS_PTRACE"]
        else:  # minimal
            image = "hexstrike-ai:multi-tenant-minimal"
            cpu_limit = 1.0
            mem_limit = "1g"
            cpu_reservation = 0.25
            mem_reservation = "256m"
            caps = ["NET_RAW", "NET_ADMIN"]

        # Ensure network exists
        self._ensure_network()

        # Ensure shared volumes exist
        self._ensure_shared_volumes()

        # Create client-specific volumes
        data_volume = f"client-{client_id}-data"
        reports_volume = f"client-{client_id}-reports"
        logs_volume = f"client-{client_id}-logs"

        for vol_name in [data_volume, reports_volume, logs_volume]:
            try:
                self.client.volumes.get(vol_name)
            except docker.errors.NotFound:
                self.client.volumes.create(name=vol_name)

        # Environment variables
        environment = {
            "HEXSTRIKE_PORT": "8888",
            "HEXSTRIKE_HOST": "0.0.0.0",
            "PYTHONUNBUFFERED": "1",
            "TZ": "UTC",
            "INSTALL_MODE": plan,
            "CLIENT_ID": client_id,
            "CLIENT_NAME": client_name or client_id,
        }

        if custom_env:
            environment.update(custom_env)

        # Container labels
        labels = {
            "hexstrike.tenant": "true",
            "hexstrike.client.id": client_id,
            "hexstrike.client.name": client_name or client_id,
            "hexstrike.client.plan": plan,
            "hexstrike.created": datetime.now().isoformat(),
        }

        # Volumes configuration
        volumes = {
            "shared-wordlists": {"bind": "/usr/share/wordlists", "mode": "ro"},
            "shared-nuclei-templates": {"bind": "/root/nuclei-templates", "mode": "ro"},
            data_volume: {"bind": "/app/data", "mode": "rw"},
            reports_volume: {"bind": "/app/reports", "mode": "rw"},
            logs_volume: {"bind": "/app/logs", "mode": "rw"},
        }

        # Create container
        try:
            container = self.client.containers.run(
                image=image,
                name=container_name,
                detach=True,
                ports={"8888/tcp": host_port},
                environment=environment,
                volumes=volumes,
                labels=labels,
                network=self.network_name,
                restart_policy={"Name": "unless-stopped"},
                security_opt=["no-new-privileges:true"],
                cap_drop=["ALL"],
                cap_add=caps,
                nano_cpus=int(cpu_limit * 1e9),
                mem_limit=mem_limit,
                mem_reservation=mem_reservation,
                log_config={
                    "Type": "json-file",
                    "Config": {"max-size": "10m", "max-file": "3"}
                },
                healthcheck={
                    "test": ["CMD", "curl", "-f", "http://localhost:8888/health"],
                    "interval": 30000000000,  # 30s in nanoseconds
                    "timeout": 10000000000,    # 10s
                    "retries": 3,
                    "start_period": 40000000000  # 40s
                }
            )

            return {
                "status": "created",
                "message": f"Container {container_name} created successfully",
                "container_id": container.short_id,
                "client_id": client_id,
                "plan": plan,
                "port": host_port,
                "url": f"http://localhost:{host_port}",
                "health_url": f"http://localhost:{host_port}/health",
            }

        except docker.errors.ImageNotFound:
            return {
                "status": "error",
                "message": f"Image {image} not found. Build it first with: docker-compose -f {self.compose_file} build hexstrike-template"
            }
        except docker.errors.APIError as e:
            return {"status": "error", "message": str(e)}

    def list_clients(self, show_all: bool = False) -> List[Dict]:
        """List all client containers"""
        containers = self.client.containers.list(
            all=show_all,
            filters={"label": "hexstrike.tenant=true"}
        )

        clients = []
        for container in containers:
            labels = container.labels
            port_info = container.ports.get('8888/tcp', [])
            host_port = port_info[0]['HostPort'] if port_info else 'N/A'

            # Get resource stats if running
            stats = None
            if container.status == "running":
                try:
                    stats_obj = container.stats(stream=False)
                    cpu_delta = stats_obj['cpu_stats']['cpu_usage']['total_usage'] - \
                                stats_obj['precpu_stats']['cpu_usage']['total_usage']
                    system_delta = stats_obj['cpu_stats']['system_cpu_usage'] - \
                                   stats_obj['precpu_stats']['system_cpu_usage']
                    cpu_percent = (cpu_delta / system_delta) * 100.0 if system_delta > 0 else 0

                    mem_usage = stats_obj['memory_stats']['usage'] / (1024 * 1024)  # MB
                    mem_limit = stats_obj['memory_stats']['limit'] / (1024 * 1024)  # MB
                    mem_percent = (mem_usage / mem_limit) * 100.0 if mem_limit > 0 else 0

                    stats = {
                        "cpu_percent": round(cpu_percent, 2),
                        "memory_mb": round(mem_usage, 2),
                        "memory_limit_mb": round(mem_limit, 2),
                        "memory_percent": round(mem_percent, 2)
                    }
                except:
                    pass

            clients.append({
                "container_id": container.short_id,
                "container_name": container.name,
                "client_id": labels.get("hexstrike.client.id"),
                "client_name": labels.get("hexstrike.client.name"),
                "plan": labels.get("hexstrike.client.plan"),
                "status": container.status,
                "port": host_port,
                "url": f"http://localhost:{host_port}" if host_port != 'N/A' else 'N/A',
                "created": labels.get("hexstrike.created"),
                "uptime": self._get_uptime(container),
                "stats": stats
            })

        return clients

    def get_client(self, client_id: str) -> Optional[Dict]:
        """Get specific client information"""
        clients = self.list_clients(show_all=True)
        for client in clients:
            if client["client_id"] == client_id:
                return client
        return None

    def start_client(self, client_id: str) -> Dict:
        """Start a stopped client container"""
        container_name = f"hexstrike-client-{client_id}"
        try:
            container = self.client.containers.get(container_name)
            container.start()
            return {
                "status": "started",
                "message": f"Container {container_name} started",
                "container_id": container.short_id
            }
        except docker.errors.NotFound:
            return {"status": "error", "message": f"Container {container_name} not found"}
        except docker.errors.APIError as e:
            return {"status": "error", "message": str(e)}

    def stop_client(self, client_id: str, timeout: int = 30) -> Dict:
        """Stop a running client container"""
        container_name = f"hexstrike-client-{client_id}"
        try:
            container = self.client.containers.get(container_name)
            container.stop(timeout=timeout)
            return {
                "status": "stopped",
                "message": f"Container {container_name} stopped",
                "container_id": container.short_id
            }
        except docker.errors.NotFound:
            return {"status": "error", "message": f"Container {container_name} not found"}
        except docker.errors.APIError as e:
            return {"status": "error", "message": str(e)}

    def remove_client(self, client_id: str, remove_volumes: bool = False) -> Dict:
        """Remove a client container"""
        container_name = f"hexstrike-client-{client_id}"
        try:
            container = self.client.containers.get(container_name)

            # Stop if running
            if container.status == "running":
                container.stop(timeout=10)

            # Remove container
            container.remove(v=remove_volumes)

            # Optionally remove volumes
            if remove_volumes:
                for vol_name in [f"client-{client_id}-data",
                                f"client-{client_id}-reports",
                                f"client-{client_id}-logs"]:
                    try:
                        volume = self.client.volumes.get(vol_name)
                        volume.remove()
                    except docker.errors.NotFound:
                        pass

            return {
                "status": "removed",
                "message": f"Container {container_name} removed",
                "volumes_removed": remove_volumes
            }
        except docker.errors.NotFound:
            return {"status": "error", "message": f"Container {container_name} not found"}
        except docker.errors.APIError as e:
            return {"status": "error", "message": str(e)}

    def restart_client(self, client_id: str, timeout: int = 30) -> Dict:
        """Restart a client container"""
        container_name = f"hexstrike-client-{client_id}"
        try:
            container = self.client.containers.get(container_name)
            container.restart(timeout=timeout)
            return {
                "status": "restarted",
                "message": f"Container {container_name} restarted",
                "container_id": container.short_id
            }
        except docker.errors.NotFound:
            return {"status": "error", "message": f"Container {container_name} not found"}
        except docker.errors.APIError as e:
            return {"status": "error", "message": str(e)}

    def logs_client(self, client_id: str, tail: int = 100, follow: bool = False) -> Dict:
        """Get client container logs"""
        container_name = f"hexstrike-client-{client_id}"
        try:
            container = self.client.containers.get(container_name)
            logs = container.logs(tail=tail, follow=follow, stream=follow)

            if follow:
                return {"status": "streaming", "logs": logs}
            else:
                return {"status": "success", "logs": logs.decode('utf-8')}
        except docker.errors.NotFound:
            return {"status": "error", "message": f"Container {container_name} not found"}
        except docker.errors.APIError as e:
            return {"status": "error", "message": str(e)}

    def cleanup_idle_clients(self, idle_hours: int = 24) -> Dict:
        """Remove containers idle for specified hours"""
        cutoff = datetime.now() - timedelta(hours=idle_hours)
        removed = []

        clients = self.list_clients(show_all=True)
        for client in clients:
            if client["status"] in ["exited", "dead"]:
                created = datetime.fromisoformat(client["created"])
                if created < cutoff:
                    result = self.remove_client(client["client_id"], remove_volumes=True)
                    if result["status"] == "removed":
                        removed.append(client["client_id"])

        return {
            "status": "success",
            "removed_count": len(removed),
            "removed_clients": removed
        }

    def _ensure_network(self):
        """Ensure HexStrike network exists"""
        try:
            self.client.networks.get(self.network_name)
        except docker.errors.NotFound:
            self.client.networks.create(
                self.network_name,
                driver="bridge",
                ipam=docker.types.IPAMConfig(
                    pool_configs=[
                        docker.types.IPAMPool(
                            subnet="172.30.0.0/16",
                            gateway="172.30.0.1"
                        )
                    ]
                )
            )

    def _ensure_shared_volumes(self):
        """Ensure shared volumes exist"""
        for vol_name in ["shared-wordlists", "shared-nuclei-templates"]:
            try:
                self.client.volumes.get(vol_name)
            except docker.errors.NotFound:
                self.client.volumes.create(name=vol_name)

    def _get_uptime(self, container) -> str:
        """Calculate container uptime"""
        if container.status != "running":
            return "N/A"

        try:
            started = container.attrs['State']['StartedAt']
            started_dt = datetime.strptime(started.split('.')[0], "%Y-%m-%dT%H:%M:%S")
            uptime = datetime.now() - started_dt

            days = uptime.days
            hours, remainder = divmod(uptime.seconds, 3600)
            minutes, seconds = divmod(remainder, 60)

            if days > 0:
                return f"{days}d {hours}h {minutes}m"
            elif hours > 0:
                return f"{hours}h {minutes}m"
            else:
                return f"{minutes}m {seconds}s"
        except:
            return "Unknown"


def main():
    """CLI interface"""
    parser = argparse.ArgumentParser(
        description="HexStrike AI Multi-Tenant Container Orchestrator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Create a new client container
  %(prog)s create --client-id=client1 --plan=minimal --name="Acme Corp"

  # List all running clients
  %(prog)s list

  # List all clients (including stopped)
  %(prog)s list --all

  # Get specific client info
  %(prog)s get --client-id=client1

  # Stop a client
  %(prog)s stop --client-id=client1

  # Start a client
  %(prog)s start --client-id=client1

  # Remove a client (keep data)
  %(prog)s remove --client-id=client1

  # Remove a client (delete data)
  %(prog)s remove --client-id=client1 --remove-volumes

  # View client logs
  %(prog)s logs --client-id=client1 --tail=50

  # Cleanup idle containers
  %(prog)s cleanup --idle-hours=48
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # Create command
    create_parser = subparsers.add_parser("create", help="Create new client container")
    create_parser.add_argument("--client-id", required=True, help="Unique client ID")
    create_parser.add_argument("--plan", choices=["minimal", "full"], default="minimal", help="Service plan")
    create_parser.add_argument("--name", help="Client name")

    # List command
    list_parser = subparsers.add_parser("list", help="List client containers")
    list_parser.add_argument("--all", action="store_true", help="Show all (including stopped)")
    list_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Get command
    get_parser = subparsers.add_parser("get", help="Get client information")
    get_parser.add_argument("--client-id", required=True, help="Client ID")
    get_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Start command
    start_parser = subparsers.add_parser("start", help="Start client container")
    start_parser.add_argument("--client-id", required=True, help="Client ID")

    # Stop command
    stop_parser = subparsers.add_parser("stop", help="Stop client container")
    stop_parser.add_argument("--client-id", required=True, help="Client ID")
    stop_parser.add_argument("--timeout", type=int, default=30, help="Stop timeout (seconds)")

    # Remove command
    remove_parser = subparsers.add_parser("remove", help="Remove client container")
    remove_parser.add_argument("--client-id", required=True, help="Client ID")
    remove_parser.add_argument("--remove-volumes", action="store_true", help="Also remove volumes")

    # Restart command
    restart_parser = subparsers.add_parser("restart", help="Restart client container")
    restart_parser.add_argument("--client-id", required=True, help="Client ID")

    # Logs command
    logs_parser = subparsers.add_parser("logs", help="View client logs")
    logs_parser.add_argument("--client-id", required=True, help="Client ID")
    logs_parser.add_argument("--tail", type=int, default=100, help="Number of lines to show")
    logs_parser.add_argument("--follow", action="store_true", help="Follow log output")

    # Cleanup command
    cleanup_parser = subparsers.add_parser("cleanup", help="Cleanup idle containers")
    cleanup_parser.add_argument("--idle-hours", type=int, default=24, help="Idle threshold (hours)")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    orchestrator = HexStrikeOrchestrator()

    # Execute command
    if args.command == "create":
        result = orchestrator.create_client(
            client_id=args.client_id,
            plan=args.plan,
            client_name=args.name
        )
        print(json.dumps(result, indent=2))

    elif args.command == "list":
        clients = orchestrator.list_clients(show_all=args.all)
        if args.json:
            print(json.dumps(clients, indent=2))
        else:
            if not clients:
                print("No client containers found.")
            else:
                print(f"\n{'Container ID':<15} {'Client ID':<20} {'Plan':<10} {'Status':<12} {'Port':<8} {'Uptime':<15} {'CPU%':<8} {'Memory':<15}")
                print("=" * 130)
                for client in clients:
                    stats = client.get('stats')
                    cpu_str = f"{stats['cpu_percent']:.1f}%" if stats else "N/A"
                    mem_str = f"{stats['memory_mb']:.0f}/{stats['memory_limit_mb']:.0f}MB" if stats else "N/A"

                    print(f"{client['container_id']:<15} {client['client_id']:<20} {client['plan']:<10} "
                          f"{client['status']:<12} {str(client['port']):<8} {client['uptime']:<15} "
                          f"{cpu_str:<8} {mem_str:<15}")

    elif args.command == "get":
        client = orchestrator.get_client(args.client_id)
        if client:
            if args.json:
                print(json.dumps(client, indent=2))
            else:
                print(f"\nClient Information:")
                print(f"  Client ID:      {client['client_id']}")
                print(f"  Client Name:    {client['client_name']}")
                print(f"  Container ID:   {client['container_id']}")
                print(f"  Plan:           {client['plan']}")
                print(f"  Status:         {client['status']}")
                print(f"  Port:           {client['port']}")
                print(f"  URL:            {client['url']}")
                print(f"  Uptime:         {client['uptime']}")
                print(f"  Created:        {client['created']}")
                if client.get('stats'):
                    print(f"  CPU:            {client['stats']['cpu_percent']:.2f}%")
                    print(f"  Memory:         {client['stats']['memory_mb']:.0f}MB / {client['stats']['memory_limit_mb']:.0f}MB ({client['stats']['memory_percent']:.1f}%)")
        else:
            print(f"Client {args.client_id} not found.")

    elif args.command == "start":
        result = orchestrator.start_client(args.client_id)
        print(json.dumps(result, indent=2))

    elif args.command == "stop":
        result = orchestrator.stop_client(args.client_id, timeout=args.timeout)
        print(json.dumps(result, indent=2))

    elif args.command == "remove":
        result = orchestrator.remove_client(args.client_id, remove_volumes=args.remove_volumes)
        print(json.dumps(result, indent=2))

    elif args.command == "restart":
        result = orchestrator.restart_client(args.client_id)
        print(json.dumps(result, indent=2))

    elif args.command == "logs":
        result = orchestrator.logs_client(args.client_id, tail=args.tail, follow=args.follow)
        if result["status"] == "streaming":
            for line in result["logs"]:
                print(line.decode('utf-8'), end='')
        elif result["status"] == "success":
            print(result["logs"])
        else:
            print(json.dumps(result, indent=2))

    elif args.command == "cleanup":
        result = orchestrator.cleanup_idle_clients(idle_hours=args.idle_hours)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
