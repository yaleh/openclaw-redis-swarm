# OpenClaw Redis Swarm

Distributed task orchestration for OpenClaw using Redis.

[![Tests](https://github.com/yaleh/openclaw-redis-swarm/actions/workflows/test.yml/badge.svg)](https://github.com/yaleh/openclaw-redis-swarm/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Overview

OpenClaw Redis Swarm provides non-blocking, distributed task execution across multiple OpenClaw instances. It uses Redis as the message broker and supports both system tasks and LLM-powered agent tasks.

```
┌─────────────┐      ┌─────────────┐      ┌─────────────┐
│  Dispatcher │─────▶│    Redis    │◀─────│    Worker   │
│  (Main)     │      │   Queue     │      │  (Instance) │
└─────────────┘      └─────────────┘      └─────────────┘
        │                                        │
        ▼                                        ▼
┌─────────────┐                          ┌─────────────┐
│  Collector  │◀─────────────────────────│   Results   │
└─────────────┘                          └─────────────┘
```

## Features

- ⚡ **Non-blocking dispatch**: Tasks return in <10ms without waiting for execution
- 🔄 **Peer-to-peer mode**: Any instance can dispatch to any other instance
- 📊 **Automatic aggregation**: Built-in result collection and metrics
- 🔒 **Process isolation**: Each task runs in isolated subprocess
- 🤖 **LLM integration**: Native support for OpenClaw agent tasks
- 📈 **Real-time monitoring**: Query task status and queue depth anytime

## Quick Start

### Prerequisites

- Python 3.8+
- Redis server (configured at `172.21.0.9:6379` by default)
- OpenClaw instances with Supervisor

### Installation

```bash
# Clone repository
git clone https://github.com/yaleh/openclaw-redis-swarm.git
cd openclaw-redis-swarm

# Install dependencies
pip install redis

# Deploy to instances
./deploy.sh inst-1 inst-2 inst-3
```

### Basic Usage

```python
# Dispatch a health check to all instances
python3 src/dispatcher.py broadcast health-check '{}'

# Check network latency
python3 src/dispatcher.py inst-1 docker-network '{"target_p90_ms": 5}'

# Execute bash command
python3 src/dispatcher.py inst-2 bash '{"command": "df -h"}'

# Collect results
python3 src/collect.py <task-id-1> <task-id-2>
```

## Architecture

See [ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed design documentation.

## API Reference

See [API.md](docs/API.md) for complete API documentation.

## Task Types

| Type | Description | Example |
|------|-------------|---------|
| `health-check` | System health verification | Redis connectivity, disk space |
| `docker-network` | Network latency measurement | P90 latency to Redis |
| `cdp-screenshot` | Dashboard capture | Screenshot automation |
| `e2e-test` | End-to-end testing | Test framework execution |
| `llm-cli` | OpenClaw LLM invocation | Agent-based analysis |
| `bash` | Shell command execution | Arbitrary commands |

## Testing

```bash
# Run all tests
python3 -m unittest discover tests

# Run with coverage
bash scripts/verify-tests.sh
```

## Deployment

See [DEPLOYMENT.md](docs/DEPLOYMENT.md) for production deployment guide.

## License

MIT License - see [LICENSE](LICENSE) file.

## Contributing

Contributions welcome! Please read our [Contributing Guide](docs/CONTRIBUTING.md).
