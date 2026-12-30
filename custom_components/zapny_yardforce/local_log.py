"""Beta: tries to reach a cloud mower on the home network and writes down the result.

Nobody has seen a mower answer on the home network yet. The log should show why: whether
the address belongs to the mower, whether its ports are closed or silent, and what it
says when a connection succeeds. Only reads are ever sent, and nothing here affects the
cloud connection, which stays the only one the entities use.
"""

from __future__ import annotations

import asyncio
import errno
import logging
from pathlib import Path
import socket

from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.loader import async_get_loaded_integration
from homeassistant.util import dt as dt_util

from .const import CONF_LOCAL_HOST, CONF_MAC, DOMAIN
from .coordinator import MowerConfigEntry, MowerCoordinator, uses_cloud
from .mowap import DIRECT_PORT, Command
from .mowap.const import DIRECT_MAC
from .mowap.frame import HEARTBEAT, FrameDecoder, encode_command

_LOGGER = logging.getLogger(__name__)

# 5000 was the only open port found on the home network so far.
PORTS = (DIRECT_PORT, 5000)
INTERVAL = 300.0
CHANGE_DELAY = 30.0
CONNECT_TIMEOUT = 10.0
SILENT_TIME = 5.0
REPLY_TIME = 3.0
SESSION_TIME = 60.0
HEARTBEAT_INTERVAL = 5.0

MAX_FILE_SIZE = 500_000
MAX_SESSION_BYTES = 8_000

ARP_TABLE = Path("/proc/net/arp")

_READS = (
    Command.GET_STATE,
    Command.GET_WORK_MODE,
    Command.GET_BATTERY,
    Command.GET_FIRMWARE,
)


def log_path(hass: HomeAssistant, entry: MowerConfigEntry) -> Path:
    """Where the log of a mower is."""
    return Path(hass.config.path(f"{DOMAIN}_local_{entry.data[CONF_MAC]}.log"))


def _old_path(path: Path) -> Path:
    return path.with_suffix(".old.log")


def read_log(path: Path) -> list[str]:
    """Return all lines, oldest first."""
    lines: list[str] = []
    for part in (_old_path(path), path):
        if part.exists():
            lines += part.read_text(encoding="utf-8").splitlines()
    return lines


def delete_log(path: Path) -> None:
    """Delete the log."""
    for part in (_old_path(path), path):
        part.unlink(missing_ok=True)


def _append(path: Path, lines: list[str]) -> None:
    if path.exists() and path.stat().st_size > MAX_FILE_SIZE:
        path.replace(_old_path(path))
    with path.open("a", encoding="utf-8") as file:
        file.writelines(f"{line}\n" for line in lines)


@callback
def async_start_local_log(hass: HomeAssistant, entry: MowerConfigEntry) -> None:
    """Start the log if the user entered the mower's address on the home network."""
    if uses_cloud(entry) and (host := entry.options.get(CONF_LOCAL_HOST)):
        LocalLog(hass, entry, host).async_start()


class LocalLog:
    """Tries the ports again and again, and whenever the cloud reports a change."""

    def __init__(self, hass: HomeAssistant, entry: MowerConfigEntry, host: str) -> None:
        self._hass = hass
        self._entry = entry
        self._coordinator: MowerCoordinator = entry.runtime_data.coordinator
        self._host = host
        self._mac = bytes.fromhex(entry.data[CONF_MAC])
        self._path = log_path(hass, entry)
        self._lines: list[str] = []
        self._write_failed = False
        self._changed = asyncio.Event()
        self._cloud_status = self._read_cloud_status()

    @callback
    def async_start(self) -> None:
        """Run until the mower is unloaded."""
        version = async_get_loaded_integration(self._hass, DOMAIN).version
        self._log(
            f"=== started, integration {version}, Home Assistant {HA_VERSION}, "
            f"address {self._host}, MAC in the cloud {self._mac.hex(':')}"
        )
        remove: CALLBACK_TYPE = self._coordinator.async_add_listener(self._handle_cloud)
        self._entry.async_on_unload(remove)
        self._entry.async_on_unload(self._flush)
        self._entry.async_create_background_task(
            self._hass, self._run(), f"{DOMAIN} local log"
        )

    def _log(self, text: str) -> None:
        self._lines.append(f"{dt_util.now():%Y-%m-%d %H:%M:%S} {text}")

    async def _flush(self) -> None:
        lines, self._lines = self._lines, []
        if not lines:
            return
        try:
            await self._hass.async_add_executor_job(_append, self._path, lines)
        except OSError as err:
            if not self._write_failed:
                _LOGGER.warning("Cannot write %s: %s", self._path, err)
            self._write_failed = True

    def _read_cloud_status(self) -> tuple[bool, bool | None, int | None]:
        client = self._coordinator.client
        return client.connected, client.online, client.data.state

    @callback
    def _handle_cloud(self) -> None:
        try:
            self._note_cloud_change()
        except Exception:
            # An error here would keep the entities from being updated.
            _LOGGER.debug("Cannot note the change", exc_info=True)

    def _note_cloud_change(self) -> None:
        if (status := self._read_cloud_status()) != self._cloud_status:
            self._cloud_status = status
            self._log(f"cloud changed: {self._describe_cloud()}")
            self._changed.set()

    def _describe_cloud(self) -> str:
        client = self._coordinator.client
        data = client.data
        return (
            f"connected={client.connected} mower_online={client.online} "
            f"state={data.state!r} work_mode={data.work_mode!r} "
            f"battery={data.battery_level}"
        )

    async def _run(self) -> None:
        while True:
            self._changed.clear()
            try:
                await self._attempt()
            except Exception as err:
                _LOGGER.debug("Attempt failed", exc_info=True)
                self._log(f"attempt failed: {err!r}")
            await self._flush()
            try:
                async with asyncio.timeout(INTERVAL):
                    await self._changed.wait()
            except TimeoutError:
                continue
            await asyncio.sleep(CHANGE_DELAY)

    async def _attempt(self) -> None:
        self._log(f"--- attempt, cloud: {self._describe_cloud()}")
        for port in PORTS:
            await self._try_port(port)
            await self._flush()
        # Last, because the attempts above make the system look the address up.
        self._log(await self._describe_owner())

    async def _try_port(self, port: int) -> None:
        loop = asyncio.get_running_loop()
        started = loop.time()
        try:
            async with asyncio.timeout(CONNECT_TIMEOUT):
                reader, writer = await asyncio.open_connection(self._host, port)
        except OSError as err:  # includes TimeoutError
            took = loop.time() - started
            self._log(f"port {port}: {_explain(err)} ({took:.1f} s, {err!r})")
            return
        self._log(f"port {port}: CONNECTED in {loop.time() - started:.2f} s")
        await self._flush()
        try:
            await self._talk(port, reader, writer)
        finally:
            writer.close()

    async def _talk(
        self, port: int, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Listen, then ask, then keep listening. Ends early if the mower hangs up."""
        frames = 0
        received = 0

        async def receive() -> str:
            nonlocal frames, received
            decoder = FrameDecoder()
            while data := await reader.read(1024):
                if received < MAX_SESSION_BYTES:
                    self._log(f"port {port}: < {data.hex(' ')}  {data!r}")
                received += len(data)
                for frame in decoder.feed(data):
                    frames += 1
                    if received < MAX_SESSION_BYTES:
                        self._log(f"port {port}:   {frame}")
            return "closed by the other side"

        async def send(raw: bytes, label: str) -> None:
            self._log(f"port {port}: > {raw.hex(' ')}  {label}")
            writer.write(raw)
            await writer.drain()

        async def ask() -> str:
            await asyncio.sleep(SILENT_TIME)
            await send(HEARTBEAT, "heartbeat")
            await asyncio.sleep(REPLY_TIME)
            # The app uses zeros on the hotspot and the real MAC in the cloud.
            for mac, name in ((DIRECT_MAC, "zero MAC"), (self._mac, "real MAC")):
                for command in _READS:
                    await send(encode_command(command, mac=mac), command.name)
                    await asyncio.sleep(REPLY_TIME)
                self._log(f"port {port}: {frames} frames received after {name}")
            while True:
                writer.write(HEARTBEAT)
                await writer.drain()
                await asyncio.sleep(HEARTBEAT_INTERVAL)

        tasks = [asyncio.create_task(receive()), asyncio.create_task(ask())]
        try:
            done, _ = await asyncio.wait(
                tasks, timeout=SESSION_TIME, return_when=asyncio.FIRST_COMPLETED
            )
            reason = "closed by us after the planned time"
            if done:
                task = done.pop()
                reason = repr(task.exception()) if task.exception() else task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        self._log(
            f"port {port}: {reason}, received {received} bytes, {frames} valid frames"
        )

    async def _describe_owner(self) -> str:
        """Compare the MAC behind the address with the one the cloud knows."""
        try:
            found = await asyncio.get_running_loop().getaddrinfo(
                self._host, None, family=socket.AF_INET
            )
            address = str(found[0][4][0])
            table = await self._hass.async_add_executor_job(ARP_TABLE.read_text)
        except OSError as err:
            return f"owner of the address: unknown ({err!r})"
        macs = _parse_arp(table)
        mower = self._mac.hex(":")
        elsewhere = [ip for ip, mac in macs.items() if mac == mower and ip != address]
        hint = f", the mower's MAC is at {', '.join(elsewhere)}" if elsewhere else ""
        if (mac := macs.get(address)) is None:
            return f"owner of the address: not in the ARP table{hint}"
        verdict = "SAME as" if mac == mower else "DIFFERENT from"
        return f"owner of the address: {mac}, {verdict} the cloud's {mower}{hint}"


def _parse_arp(table: str) -> dict[str, str]:
    """Return the MACs by address, without entries that got no answer."""
    macs = {}
    for line in table.splitlines()[1:]:
        columns = line.split()
        if len(columns) >= 4 and columns[3] != "00:00:00:00:00:00":
            macs[columns[0]] = columns[3].lower()
    return macs


def _explain(err: OSError) -> str:
    if isinstance(err, ConnectionRefusedError):
        return "REFUSED, a device is there but nothing listens on this port"
    if isinstance(err, TimeoutError):
        return "NO ANSWER, the device sleeps, is off or drops the packets"
    if isinstance(err, socket.gaierror):
        return "UNKNOWN NAME"
    if err.errno in (errno.EHOSTUNREACH, errno.EHOSTDOWN):
        return "UNREACHABLE, no device at this address"
    if err.errno == errno.ENETUNREACH:
        return "NO ROUTE to this network"
    return "FAILED"
