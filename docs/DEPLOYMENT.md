# Deployment Guide

## Prerequisites

- Python 3.8+
- Redis server (v6.0+)
- Supervisor (for production)
- OpenClaw instances (inst-1, inst-2, inst-3)

## Quick Deploy

```bash
# Clone repository
git clone https://github.com/yaleh/openclaw-redis-swarm.git
cd openclaw-redis-swarm

# Deploy to all instances
./scripts/deploy.sh inst-1 inst-2 inst-3

# Verify deployment
./scripts/verify.sh
```

## Manual Deployment

### 1. Main Instance Setup

```bash
# Copy code to main instance
cp -r src/ /opt/openclaw-redis-swarm/

# Install dependencies
pip install redis

# Test dispatcher
python3 /opt/openclaw-redis-swarm/dispatcher.py broadcast health-check '{}'
```

### 2. Worker Instance Setup

On each worker instance (inst-1, inst-2, inst-3):

```bash
# Install Supervisor
sudo apt-get install supervisor

# Copy worker code
sudo mkdir -p /opt/openclaw-redis-swarm
sudo cp src/worker_async.py /opt/openclaw-redis-swarm/
sudo cp config/supervisor-redis-swarm.conf /etc/supervisor/conf.d/

# Update instance ID in config
sudo sed -i 's/inst-1/inst-N/g' /etc/supervisor/conf.d/redis-swarm.conf

# Start worker
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start redis-swarm-worker
```

### 3. Verify Workers

```bash
# Check all workers
for i in 1 2 3; do
  echo "=== inst-$i ==="
  docker exec openmolt-inst-$i supervisorctl status redis-swarm-worker
done
```

## Configuration

### Redis Connection

Edit `src/dispatcher.py` and `src/worker_async.py`:

```python
REDIS_HOST = '172.21.0.9'  # Your Redis host
REDIS_PORT = 6379
```

### Supervisor Config

```ini
[program:redis-swarm-worker]
command=python3 /opt/openclaw-redis-swarm/worker_async.py --instance %(ENV_INSTANCE_ID)s
user=node
autostart=true
autorestart=true
environment=INSTANCE_ID="%(ENV_INSTANCE_ID)s"
```

## Production Checklist

- [ ] Redis authentication enabled
- [ ] Firewall rules for Redis port
- [ ] Log rotation configured
- [ ] Monitoring alerts for queue depth
- [ ] Backup strategy for task results
- [ ] SSL/TLS for Redis (if remote)

## Troubleshooting

### Worker not starting

```bash
# Check logs
sudo tail -f /var/log/supervisor/redis-swarm-worker.log

# Verify Python path
which python3
python3 -c "import redis; print('OK')"
```

### Tasks not executing

```bash
# Check Redis connection
redis-cli -h 172.21.0.9 ping

# Check queue depth
python3 src/status.py --workload inst-1
```

### High latency

- Check Redis server load
- Increase worker threads (modify worker_async.py)
- Consider Redis clustering
