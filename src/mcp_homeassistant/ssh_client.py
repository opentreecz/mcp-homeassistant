"""Home Assistant SSH client for direct shell, 'ha' CLI, and YAML file management."""

from __future__ import annotations

import datetime
import logging
import os
import posixpath
import re
from typing import Dict, List, Optional, Tuple

import paramiko

from .config import Config, get_config

logger = logging.getLogger(__name__)


class SSHClientError(Exception):
    """Exception raised when an SSH operation fails."""


class HomeAssistantSSHClient:
    """Client for executing SSH operations on a Home Assistant host."""

    def __init__(self, config: Optional[Config] = None):
        self.config = config or get_config()
        self._client: Optional[paramiko.SSHClient] = None

    def _ensure_connected(self) -> paramiko.SSHClient:
        """Establish or verify active SSH connection."""
        if not self.config.ssh_enabled:
            raise SSHClientError("SSH management is disabled (HASS_SSH_ENABLED=false).")

        if not self.config.ssh_host:
            raise SSHClientError("SSH host is not configured (HASS_SSH_HOST).")

        if self._client is not None:
            transport = self._client.get_transport()
            if transport is not None and transport.is_active():
                return self._client
            self.close()

        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        connect_kwargs: Dict[str, object] = {
            "hostname": self.config.ssh_host,
            "port": self.config.ssh_port,
            "username": self.config.ssh_user,
            "timeout": self.config.ssh_timeout,
        }

        if self.config.ssh_key_path:
            expanded_key = os.path.expanduser(self.config.ssh_key_path)
            if not os.path.isfile(expanded_key):
                raise SSHClientError(f"SSH private key file not found: {expanded_key}")
            connect_kwargs["key_filename"] = expanded_key
            if self.config.ssh_key_passphrase:
                connect_kwargs["passphrase"] = self.config.ssh_key_passphrase

        if self.config.ssh_password:
            connect_kwargs["password"] = self.config.ssh_password

        try:
            client.connect(**connect_kwargs)
            self._client = client
            return client
        except Exception as exc:
            raise SSHClientError(
                f"Failed to connect to SSH {self.config.ssh_user}@{self.config.ssh_host}:{self.config.ssh_port}: {exc}"
            ) from exc

    def close(self) -> None:
        """Close the SSH connection."""
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None

    def resolve_path(self, path: str) -> str:
        """Resolve a configuration path relative to HASS_CONFIG_DIR if not absolute."""
        clean = path.strip()
        if not clean.startswith("/"):
            return posixpath.join(self.config.config_dir, clean)
        return clean

    def run_command(self, command: str, timeout: Optional[float] = None) -> Tuple[int, str, str]:
        """Execute a shell command over SSH.

        Returns:
            Tuple of (exit_code, stdout, stderr).
        """
        cmd_strip = command.strip()
        if self.config.readonly:
            # Check for modifying commands in read-only mode
            dangerous_patterns = [
                r"\brm\b",
                r"\bmkdir\b",
                r"\bcp\b",
                r"\bmv\b",
                r"\btouch\b",
                r"\breboot\b",
                r"\bshutdown\b",
                r"\bpoweroff\b",
                r"\bhalt\b",
                r"\bsystemctl\s+(restart|stop|start|reload|disable|enable)\b",
                r"\bha\s+(core|host|supervisor|os)\s+(restart|reboot|stop|update|reload)\b",
                r">",
                r">>",
            ]
            for pattern in dangerous_patterns:
                if re.search(pattern, cmd_strip):
                    raise SSHClientError(
                        f"Server is running in read-only mode (HASS_READONLY=true). Command '{cmd_strip}' blocked."
                    )

        client = self._ensure_connected()
        eff_timeout = timeout if timeout is not None else self.config.ssh_timeout
        try:
            stdin, stdout, stderr = client.exec_command(command, timeout=eff_timeout)
            exit_code = stdout.channel.recv_exit_status()
            out_str = stdout.read().decode("utf-8", errors="replace")
            err_str = stderr.read().decode("utf-8", errors="replace")
            return exit_code, out_str, err_str
        except Exception as exc:
            raise SSHClientError(f"Error executing SSH command '{command}': {exc}") from exc

    def run_ha_cli(self, subcommand: str, timeout: Optional[float] = None) -> Tuple[int, str, str]:
        """Execute a Home Assistant CLI command (e.g. 'core check', 'core restart')."""
        cmd = f"ha {subcommand.strip()}"
        return self.run_command(cmd, timeout=timeout)

    def read_file(self, remote_path: str, max_bytes: int = 2 * 1024 * 1024) -> str:
        """Read content of a remote file via SFTP."""
        client = self._ensure_connected()
        resolved = self.resolve_path(remote_path)
        try:
            sftp = client.open_sftp()
            try:
                with sftp.open(resolved, "r") as f:
                    content = f.read(max_bytes)
                    return content.decode("utf-8", errors="replace")
            finally:
                sftp.close()
        except FileNotFoundError as exc:
            raise SSHClientError(f"Remote file not found: {resolved}") from exc
        except Exception as exc:
            raise SSHClientError(f"Failed to read remote file {resolved}: {exc}") from exc

    def write_file(self, remote_path: str, content: str, backup: bool = True) -> Dict[str, str]:
        """Write content to a remote file with optional backup creation."""
        if self.config.readonly:
            raise SSHClientError(
                "Server is running in read-only mode (HASS_READONLY=true). File write blocked."
            )

        client = self._ensure_connected()
        resolved = self.resolve_path(remote_path)
        backup_created: Optional[str] = None

        try:
            sftp = client.open_sftp()
            try:
                # Create backup if requested and file exists
                if backup:
                    try:
                        sftp.stat(resolved)
                        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                        backup_created = f"{resolved}.bak_{timestamp}"
                        with (
                            sftp.open(resolved, "rb") as src,
                            sftp.open(backup_created, "wb") as dst,
                        ):
                            dst.write(src.read())
                    except FileNotFoundError:
                        pass  # File doesn't exist yet, no backup needed

                # Ensure parent directory exists
                parent_dir = posixpath.dirname(resolved)
                if parent_dir:
                    try:
                        sftp.stat(parent_dir)
                    except FileNotFoundError:
                        self.run_command(f"mkdir -p '{parent_dir}'")

                # Write content safely
                with sftp.open(resolved, "w") as f:
                    f.write(content.encode("utf-8"))

                return {
                    "path": resolved,
                    "bytes_written": str(len(content.encode("utf-8"))),
                    "backup_path": backup_created or "none",
                }
            finally:
                sftp.close()
        except Exception as exc:
            raise SSHClientError(f"Failed to write remote file {resolved}: {exc}") from exc

    def list_dir(self, remote_path: str = "") -> List[Dict[str, object]]:
        """List contents of a remote directory via SFTP."""
        client = self._ensure_connected()
        target_dir = self.resolve_path(remote_path) if remote_path else self.config.config_dir
        try:
            sftp = client.open_sftp()
            try:
                entries: List[Dict[str, object]] = []
                for attr in sftp.listdir_attr(target_dir):
                    is_dir = bool(attr.st_mode and (attr.st_mode & 0o040000))
                    entries.append(
                        {
                            "name": attr.filename,
                            "is_dir": is_dir,
                            "size": attr.st_size,
                            "mtime": attr.st_mtime,
                            "path": posixpath.join(target_dir, attr.filename),
                        }
                    )
                return sorted(entries, key=lambda x: (not x["is_dir"], x["name"]))
            finally:
                sftp.close()
        except FileNotFoundError as exc:
            raise SSHClientError(f"Remote directory not found: {target_dir}") from exc
        except Exception as exc:
            raise SSHClientError(f"Failed to list directory {target_dir}: {exc}") from exc
