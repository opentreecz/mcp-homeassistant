# Home Assistant MCP Server (`mcp-homeassistant`)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![MCP](https://img.shields.io/badge/MCP-FastMCP-brightgreen.svg)](https://modelcontextprotocol.io)

A comprehensive [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server for **Home Assistant**. It provides intelligent AI assistants—such as **OpenCode**, **Antigravity**, **Claude Desktop**, **Claude Code**, and **Codex**—with full control, configuration management, state inspection, and diagnostics over **HTTP/HTTPS REST API** and **SSH**.

---

## Architecture Overview

`mcp-homeassistant` employs a dual-channel architecture designed specifically for modern Home Assistant environments (Home Assistant OS / Supervised / Container):

```
                      ┌────────────────────────────────────────┐
                      │   AI Assistants & MCP Clients          │
                      │ (OpenCode, Claude, Antigravity, Codex) │
                      └───────────────────┬────────────────────┘
                                          │ stdio / MCP JSON-RPC
                                          ▼
                      ┌────────────────────────────────────────┐
                      │    mcp-homeassistant Server            │
                      └──────────────┬──────────────────┬──────┘
                                     │                  │
                HTTP / HTTPS REST    │                  │  SSH / SFTP
           (Bearer Access Token)     │                  │  (Host & Container)
                                     ▼                  ▼
               ┌───────────────────────┐      ┌─────────────────────────┐
               │ Home Assistant Core   │      │ Home Assistant OS Host  │
               │ - States & Attributes │      │ - 'ha' CLI Management   │
               │ - Services & Actions  │      │ - YAML Configs (/config)│
               │ - Automations/Scripts │      │ - Backups & Diagnostics │
               │ - Jinja2 Templates    │      │ - System Shell & Logs   │
               └───────────────────────┘      └─────────────────────────┘
```

1. **HTTP/HTTPS REST API**: Used for low-latency entity inspection, calling services, toggling lights/switches, triggering automations, rendering Jinja2 templates, and live config checks.
2. **SSH & SFTP**: Connects to the Home Assistant host (e.g. via the *Terminal & SSH* add-on or developer SSH on port 22/22222) to inspect, edit, and validate configuration files (`configuration.yaml`, `automations.yaml`, etc.), run `ha` CLI commands, manage backups, and inspect host logs.

---

## Features & Tool Inventory

The server exposes **22 high-level MCP tools** organized into logical domains:

### 1. Entities & States
- `hass_list_entities`: List entity states with domain filtering (e.g. `light`, `switch`, `sensor`, `climate`, `automation`) and keyword search.
- `hass_get_state`: Inspect complete state, all attributes, and timestamps of a specific entity.
- `hass_set_state`: Update entity state representation (useful for virtual entities or testing).

### 2. Services & Control
- `hass_list_services`: List available services and their parameter schemas by domain.
- `hass_call_service`: Call any Home Assistant service (e.g., `light.turn_on`, `climate.set_temperature`, `notify.persistent_notification`).
- `hass_turn_on`: Convenient shortcut for turning on lights, switches, fans, or scripts.
- `hass_turn_off`: Convenient shortcut for turning off devices.
- `hass_toggle`: Convenient shortcut for toggling entity states.

### 3. Automations & Scripts
- `hass_trigger_automation`: Immediately trigger an automation (with optional condition bypass).
- `hass_reload_automations`: Reload all automations from YAML without restarting.
- `hass_reload_scripts`: Reload all scripts from YAML without restarting.
- `hass_reload_core`: Reload all reloadable core components (groups, scenes, themes, etc.).

### 4. YAML Configuration Management
- `hass_read_config_file`: Read configuration files (e.g., `configuration.yaml`, `automations.yaml`, `scripts.yaml`, `scenes.yaml`) via SSH.
- `hass_write_config_file`: Write/edit configuration files with:
  - **Automatic local YAML syntax validation** prior to writing to avoid syntax corruption.
  - **Automatic timestamped backups** (e.g. `automations.yaml.bak_20261023_182200`).
  - **Immediate post-write validation** via Home Assistant's configuration check.
- `hass_list_config_files`: Browse configuration files and directories inside `/config`.
- `hass_check_config`: Run configuration validation using both REST API and `ha core check`.

### 5. Diagnostics & Host Management
- `hass_get_system_info`: Inspect Home Assistant Core version, location, time zone, components count, and OS supervisor health.
- `hass_get_error_logs`: Retrieve recent errors and warnings from Home Assistant error logs or `home-assistant.log`.
- `hass_restart`: Restart Home Assistant Core with pre-flight configuration validation (prevents rebooting on broken config).
- `hass_render_template`: Test and evaluate Jinja2 template expressions against Home Assistant's state engine.
- `hass_ha_cli`: Run `ha` CLI subcommands via SSH (e.g., `core info`, `supervisor info`, `backups list`, `addons list`).
- `hass_ssh_command`: Run diagnostic shell commands on the host (protected in read-only mode).

---

## Safety & Guardrails

- **Read-Only Mode (`HASS_READONLY=true`)**: Locks down all state mutations, service calls, YAML writes, restarts, and modifying shell commands.
- **Automatic Backups**: `hass_write_config_file` automatically backs up files with timestamped extensions before applying changes.
- **Pre-flight Restart Guard**: `hass_restart` validates the configuration before restarting to prevent boot loops or broken configs.

---

## Installation

### Prerequisites
- Python 3.10 or higher
- Home Assistant instance reachable via network
- Home Assistant Long-Lived Access Token
- SSH access to Home Assistant (e.g. the standard *Terminal & SSH* add-on on port 22 or HAOS developer SSH on port 22222)

### Setup

```bash
# Clone the repository
git clone https://github.com/your-username/mcp_homeassistant.git
cd mcp_homeassistant

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies in editable mode
pip install -e .
```

---

## Configuration

Copy `.env.example` to `.env` and configure your credentials:

```bash
cp .env.example .env
```

### Environment Variables Reference

| Variable | Default | Description |
|---|---|---|
| `HASS_URL` | `http://homeassistant.local:8123` | Base URL of Home Assistant |
| `HASS_TOKEN` | *(Required)* | Long-Lived Access Token created in Home Assistant User Profile |
| `HASS_VERIFY_SSL` | `true` | Verify SSL certificates (set to `false` for self-signed certificates) |
| `HASS_TIMEOUT` | `30` | HTTP request timeout in seconds |
| `HASS_SSH_ENABLED` | `true` | Enable SSH tools (`ha` CLI, config file read/write) |
| `HASS_SSH_HOST` | Hostname from `HASS_URL` | SSH hostname or IP |
| `HASS_SSH_PORT` | `22` | SSH port (typically `22` or `22222` for HAOS debug) |
| `HASS_SSH_USER` | `root` | SSH user |
| `HASS_SSH_KEY_PATH` | `~/.ssh/id_ed25519` | Path to private SSH key |
| `HASS_SSH_KEY_PASSPHRASE`| *(Optional)* | SSH key passphrase if encrypted |
| `HASS_SSH_PASSWORD` | *(Optional)* | SSH password (used if key not provided) |
| `HASS_SSH_TIMEOUT` | `30` | SSH command timeout in seconds |
| `HASS_CONFIG_DIR` | `/config` | Path to config directory on remote host |
| `HASS_READONLY` | `false` | When `true`, blocks all mutating actions |

---

## Client Integration Guides

### 1. Claude Desktop

Add the server to your `claude_desktop_config.json`:

- **Linux**: `~/.config/Claude/claude_desktop_config.json`
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "homeassistant": {
      "command": "/home/lukas/git/mcp_homeassistant/.venv/bin/mcp-homeassistant",
      "env": {
        "HASS_URL": "http://homeassistant.local:8123",
        "HASS_TOKEN": "your_long_lived_access_token_here",
        "HASS_SSH_ENABLED": "true",
        "HASS_SSH_HOST": "homeassistant.local",
        "HASS_SSH_PORT": "22",
        "HASS_SSH_USER": "root",
        "HASS_SSH_KEY_PATH": "/home/lukas/.ssh/id_ed25519"
      }
    }
  }
}
```

---

### 2. Claude Code

Run with `claude mcp add`:

```bash
claude mcp add homeassistant -- /home/lukas/git/mcp_homeassistant/.venv/bin/mcp-homeassistant
```

Or configure in your project's `.mcp.json` or `~/.claude/config.json`:

```json
{
  "mcpServers": {
    "homeassistant": {
      "command": "/home/lukas/git/mcp_homeassistant/.venv/bin/mcp-homeassistant",
      "env": {
        "HASS_URL": "http://homeassistant.local:8123",
        "HASS_TOKEN": "your_long_lived_access_token_here",
        "HASS_SSH_ENABLED": "true",
        "HASS_SSH_HOST": "homeassistant.local",
        "HASS_SSH_KEY_PATH": "/home/lukas/.ssh/id_ed25519"
      }
    }
  }
}
```

---

### 3. OpenCode

Add the server to `~/.config/opencode/opencode.json` (or your OpenCode MCP settings):

```json
{
  "mcp": {
    "servers": {
      "homeassistant": {
        "command": "/home/lukas/git/mcp_homeassistant/.venv/bin/mcp-homeassistant",
        "env": {
          "HASS_URL": "http://homeassistant.local:8123",
          "HASS_TOKEN": "your_long_lived_access_token_here",
          "HASS_SSH_ENABLED": "true",
          "HASS_SSH_HOST": "homeassistant.local",
          "HASS_SSH_PORT": "22",
          "HASS_SSH_USER": "root",
          "HASS_SSH_KEY_PATH": "/home/lukas/.ssh/id_ed25519"
        }
      }
    }
  }
}
```

---

### 4. Antigravity & Codex / VS Code

In VS Code extensions supporting MCP (e.g. Cline, Roo Code, Continue), add to your MCP settings file:

```json
{
  "mcpServers": {
    "homeassistant": {
      "command": "/home/lukas/git/mcp_homeassistant/.venv/bin/mcp-homeassistant",
      "args": ["--transport", "stdio"],
      "env": {
        "HASS_URL": "http://homeassistant.local:8123",
        "HASS_TOKEN": "your_long_lived_access_token_here",
        "HASS_SSH_ENABLED": "true",
        "HASS_SSH_HOST": "homeassistant.local",
        "HASS_SSH_KEY_PATH": "/home/lukas/.ssh/id_ed25519"
      }
    }
  }
}
```

---

## Testing & Quality Assurance

Run the test suite using pytest:

```bash
# Run all tests
.venv/bin/pytest -v

# Run with linter and formatter checks
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
```

---

## License

This project is licensed under the [MIT License](LICENSE).
