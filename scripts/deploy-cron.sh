#!/bin/bash
# Deploy redis-swarm cron jobs to all instances
# This enables automatic task dispatch and execution

echo "🚀 Redis Swarm Cron Deployment"
echo "================================"

# Function to add cron job via OpenClaw API
add_cron_job() {
    local name="$1"
    local schedule="$2"
    local message="$3"
    
    echo "Adding cron job: $name"
    # Note: Actual cron addition would use openclaw cron add command
    # For now, we document the intended configuration
}

echo ""
echo "📋 Recommended Cron Configuration:"
echo ""

cat << 'EOF'
## Main Instance (Host)

### 1. Task Dispatcher (every 5 minutes)
Name: swarm-dispatch-health
Schedule: every 5 minutes
Command: cd /home/yale/.openclaw/workspace/skills/redis-swarm && ./scripts/swarm-dispatch broadcast health-check '{}'

### 2. Task Dispatcher for BAIME tasks (every 10 minutes)
Name: swarm-dispatch-tasks
Schedule: every 10 minutes
Command: |
  cd /home/yale/.openclaw/workspace/skills/redis-swarm
  ./scripts/swarm-dispatch inst-1 docker-network '{"target_p90_ms": 5}'
  ./scripts/swarm-dispatch inst-2 cdp-screenshot '{"urls":["http://dashboard"]}'
  ./scripts/swarm-dispatch inst-3 e2e-test '{"test_count": 5}'

### 3. Result Collector (continuous - optional)
Name: swarm-collect-results
Schedule: every 5 minutes
Command: cd /home/yale/.openclaw/workspace/skills/redis-swarm && timeout 240 ./scripts/swarm-collect --timeout 240 --save

## Worker Instances (inst-1, inst-2, inst-3)

### Worker Daemon (runs continuously via systemd or screen)
Name: swarm-worker-daemon
Type: long-running service
Command: cd /home/node/clawd/skills/redis-swarm && INSTANCE_ID=inst-N ./scripts/swarm-worker --daemon

### Alternative: Polling Mode (cron-based)
Name: swarm-worker-poll
Schedule: every minute
Command: cd /home/node/clawd/skills/redis-swarm && INSTANCE_ID=inst-N ./scripts/swarm-worker --oneshot
EOF

echo ""
echo "⚠️  Note: Cron jobs should be added using:"
echo "   openclaw cron add --name <name> --schedule <schedule> --command <command>"
echo ""
echo "✅ Redis Swarm skill is ready for use!"
echo ""
echo "Quick test:"
echo "  Main:   cd skills/redis-swarm && ./scripts/swarm-dispatch inst-1 health-check '{}'"
echo "  Inst-1: cd skills/redis-swarm && INSTANCE_ID=inst-1 ./scripts/swarm-worker --oneshot"
