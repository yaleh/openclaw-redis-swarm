# OpenClaw Skill Integration

This directory contains integration files for using Redis Swarm as an OpenClaw Skill.

## Installation

1. Copy skill configuration to OpenClaw:
```bash
cp openclaw-skill.yaml ~/.openclaw/skills/redis-swarm/
```

2. Restart OpenClaw Gateway

3. Verify installation:
```bash
openclaw skills list
```

## Usage from OpenClaw

Once installed, you can use Redis Swarm directly from OpenClaw:

```
dispatch health check to all instances
dispatch docker network test to inst-1
collect results for task <id>
show queue status for inst-2
```

## Configuration

Edit `openclaw-skill.yaml` to customize:
- Redis connection settings
- Default task timeouts
- Instance mappings
