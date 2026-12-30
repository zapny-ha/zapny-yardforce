"""The log of attempts to reach a cloud mower on the home network."""

import asyncio
from collections.abc import Iterator
from pathlib import Path

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.zapny_yardforce import local_log
from custom_components.zapny_yardforce.const import DOMAIN
from custom_components.zapny_yardforce.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import value, wait_until
from .simulator import SimulatedCloud, SimulatedMower
from .test_cloud import DATA, MOWER, cloud  # noqa: F401

READS = {0x30, 0x4E, 0x83, 0x01}

pytestmark = pytest.mark.usefixtures("fast_client")


@pytest.fixture(autouse=True)
def fast_log(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, hass: HomeAssistant
) -> Iterator[None]:
    for name, seconds in {
        "INTERVAL": 0.1,
        "CHANGE_DELAY": 0.01,
        "CONNECT_TIMEOUT": 0.5,
        "SILENT_TIME": 0.02,
        "REPLY_TIME": 0.02,
        "SESSION_TIME": 0.4,
        "HEARTBEAT_INTERVAL": 0.05,
    }.items():
        monkeypatch.setattr(local_log, name, seconds)
    arp = tmp_path / "arp"
    arp.write_text(
        "IP address  HW type  Flags  HW address  Mask  Device\n"
        "127.0.0.1  0x1  0x2  A1:B2:C3:D4:E5:F6  *  eth0\n"
    )
    monkeypatch.setattr(local_log, "ARP_TABLE", arp)
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    yield


async def set_up(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, *ports: int
) -> MockConfigEntry:
    monkeypatch.setattr(local_log, "PORTS", ports)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Yard Force X50i",
        data=DATA,
        options={"local_host": "127.0.0.1"},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def log(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    return "\n".join(local_log.read_log(local_log.log_path(hass, entry)))


async def test_closed_port(
    hass: HomeAssistant,
    cloud: SimulatedCloud,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with SimulatedMower() as mower:
        port = mower.port
    entry = await set_up(hass, monkeypatch, port)
    # It goes on trying, and the mower works all the time.
    await wait_until(lambda: log(hass, entry).count(f"port {port}: REFUSED") >= 2)
    assert value(hass, MOWER) == "paused"
    text = log(hass, entry)
    assert "a1:b2:c3:d4:e5:f6, SAME as" in text
    assert "mower_online=True" in text

    cloud.set_state(12)
    await wait_until(lambda: "cloud changed: " in log(hass, entry))
    assert value(hass, MOWER) == "mowing"

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert any("REFUSED" in line for line in diagnostics["local_log"])
    for secret in ("username", "alias", "password_hash"):
        assert DATA[secret] not in str(diagnostics)

    path = local_log.log_path(hass, entry)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert not path.exists()


async def test_answering_mower_is_only_read(
    hass: HomeAssistant,
    cloud: SimulatedCloud,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with SimulatedMower() as mower:
        monkeypatch.setattr(mower, "addressed_as", _AnyMac())
        entry = await set_up(hass, monkeypatch, mower.port)
        await wait_until(lambda: "valid frames" in log(hass, entry))
        text = log(hass, entry)
        assert f"port {mower.port}: CONNECTED" in text
        assert "GET_BATTERY" in text
        assert "data=b'V1.02'" in text
        assert ", 0 valid frames" not in text
        assert set(mower.commands) == READS
        assert {raw[5:11] for raw in mower.received if raw[3] == 0} == {
            bytes(6),
            bytes.fromhex(DATA["mac"]),
        }
        assert await hass.config_entries.async_unload(entry.entry_id)
        await wait_until(lambda: not mower._writers)


class _AnyMac:
    def __eq__(self, other: object) -> bool:
        return True

    __hash__ = None


async def test_strange_device(
    hass: HomeAssistant,
    cloud: SimulatedCloud,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Something else listens, talks nonsense and hangs up."""

    async def serve(_: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(b"hello\xff")
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    async with server:
        port = server.sockets[0].getsockname()[1]
        entry = await set_up(hass, monkeypatch, port)
        await wait_until(lambda: "closed by the other side" in log(hass, entry))
        assert "68 65 6c 6c 6f ff" in log(hass, entry)
        assert value(hass, MOWER) == "paused"
        await hass.config_entries.async_unload(entry.entry_id)


async def test_unwritable_log_does_not_matter(
    hass: HomeAssistant,
    cloud: SimulatedCloud,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missing = Path(hass.config.config_dir) / "missing" / "x.log"
    monkeypatch.setattr(local_log, "log_path", lambda *_: missing)
    entry = await set_up(hass, monkeypatch, 1)
    await asyncio.sleep(0.3)
    assert entry.state is ConfigEntryState.LOADED
    assert value(hass, MOWER) == "paused"


async def test_failing_log_does_not_stop_the_mower(
    hass: HomeAssistant,
    cloud: SimulatedCloud,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await set_up(hass, monkeypatch, 1)

    def fail(_: object) -> str:
        raise RuntimeError

    monkeypatch.setattr(local_log.LocalLog, "_describe_cloud", fail)
    cloud.set_state(12)
    await wait_until(lambda: value(hass, MOWER) == "mowing")


async def test_option(
    hass: HomeAssistant,
    cloud: SimulatedCloud,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry = await set_up(hass, monkeypatch, 1)
    for entered, stored in ((" 127.0.0.1 ", "127.0.0.1"), (" ", None)):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            {"model": "x50i", "drying_time": 120, "local_host": entered},
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        assert entry.options.get("local_host") == stored


def test_log_stays_small(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(local_log, "MAX_FILE_SIZE", 100)
    path = tmp_path / "x.log"
    for number in range(50):
        local_log._append(path, [f"line {number:03}"])
    lines = local_log.read_log(path)
    assert lines[-1] == "line 049"
    assert 10 < len(lines) < 30


def test_owner_of_an_address() -> None:
    table = (
        "IP address HW type Flags HW address Mask Device\n"
        "192.168.1.58 0x1 0x2 B4:E6:2D:00:00:01 * eth0\n"
        "192.168.1.59 0x1 0x0 00:00:00:00:00:00 * eth0\n"
    )
    assert local_log._parse_arp(table) == {"192.168.1.58": "b4:e6:2d:00:00:01"}
