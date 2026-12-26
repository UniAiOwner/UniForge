"""WS-02/WS-04: Safe Non-Destructive ADB Target Device Selector."""

from __future__ import annotations

from typing import Optional

from ui_designer.verification.models import AndroidDeviceInfo, RuntimeEnvironmentReport


def select_target_device(
    env: RuntimeEnvironmentReport,
    target_serial: Optional[str] = None,
) -> AndroidDeviceInfo:
    """Select an authorized ready device deterministically or fail closed."""
    by_serial = {d.serial: d for d in env.devices}
    if target_serial is not None:
        dev = by_serial.get(target_serial)
        if dev is None:
            raise LookupError(f"Requested ADB device '{target_serial}' is not connected.")
        if dev.state != "device":
            raise RuntimeError(f"ADB device '{target_serial}' is not ready (state={dev.state}).")
        return dev

    ready = [d for d in env.devices if d.state == "device"]
    if not ready:
        raise RuntimeError("No ready Android device or running emulator connected.")
    if len(ready) > 1:
        serials = ", ".join(d.serial for d in ready)
        raise ValueError(f"Multiple ready Android devices connected ({serials}); specify --device explicitly.")
    return ready[0]
