# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""GET /api/wifi/link: how good each device's WiFi link with the Pi is, and which one is the asking
browser. Inside the droid the Pi's small antenna is behind the body, the dome and the batteries: a
link that dies (2026-12-20: the PC lost R2's WiFi with nothing in the Pi's logs) shows here first.
In AP mode the Pi 4's driver (brcmfmac) gives no signal in dBm per device, only the link's bitrate
and the packets that failed; the bitrate drops on its own as the signal weakens. As a WiFi client
(a Pi on the home WiFi) `iw link` does give the signal.
LinkLog writes to the service log when a device joins, leaves or its link changes a lot, so a lost
link can be followed afterwards (journalctl -u r2d2 | grep WiFi). Apart from ROS so it can be tested."""
import re
import subprocess

IFACE = "wlan0"
BIG_DROP = 0.5        # the link fell to half or less (or rose to double): worth a line in the log
FAILED_NOTE = 0.05    # more than 5 % of the packets sent since the last look failed


def _num(text, pattern, cast=float):
    m = re.search(pattern, text)
    return cast(m.group(1)) if m else None


def parse_stations(text):
    """`iw dev wlan0 station dump` -> [{mac, tx_mbit, rx_mbit, signal_dbm, tx_packets, tx_failed, inactive_ms}]."""
    out = []
    for block in re.split(r"(?m)^Station ", text or "")[1:]:
        mac = block.split()[0].lower()
        out.append({
            "mac": mac,
            "tx_mbit": _num(block, r"tx bitrate:\s*([\d.]+)"),
            "rx_mbit": _num(block, r"rx bitrate:\s*([\d.]+)"),
            "signal_dbm": _num(block, r"signal:\s*(-?\d+)", int),
            "tx_packets": _num(block, r"tx packets:\s*(\d+)", int),
            "tx_failed": _num(block, r"tx failed:\s*(\d+)", int),
            "inactive_ms": _num(block, r"inactive time:\s*(\d+)", int),
        })
    return out


def parse_arp(text):
    """/proc/net/arp -> {ip: mac}, without the incomplete entries (all-zero MAC)."""
    out = {}
    for line in (text or "").splitlines()[1:]:
        f = line.split()
        if len(f) >= 4 and f[3] != "00:00:00:00:00:00":
            out[f[0]] = f[3].lower()
    return out


def parse_link(text):
    """`iw dev wlan0 link` (the Pi as a WiFi client) -> {ssid, signal_dbm, tx_mbit}, or None."""
    if not text or not text.startswith("Connected"):
        return None
    m = re.search(r"SSID:\s*(.+)", text)
    return {"ssid": m.group(1).strip() if m else None, "signal_dbm": _num(text, r"signal:\s*(-?\d+)", int),
            "tx_mbit": _num(text, r"tx bitrate:\s*([\d.]+)")}


def link_payload(client_ip, iface_type, stations, arp, link):
    """The answer: mode ap | client | None, you (the asking browser's station, or None by cable),
    stations (each with its IP when the Pi knows it), link (the Pi's own, as a client)."""
    ip_of = {mac: ip for ip, mac in arp.items()}
    stations = [dict(s, ip=ip_of.get(s["mac"])) for s in stations]
    you_mac = arp.get(client_ip)
    you = next((s for s in stations if s["mac"] == you_mac), None)
    mode = "ap" if iface_type == "AP" else "client" if iface_type == "managed" else None
    return {"mode": mode, "you": you, "stations": stations, "link": link if mode == "client" else None}


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def read_link(client_ip, run=_run, arp_path="/proc/net/arp"):
    """What GET /api/wifi/link answers, read now."""
    info = run(["iw", "dev", IFACE, "info"])
    m = re.search(r"type (\w+)", info)
    iface_type = m.group(1) if m else None
    try:
        with open(arp_path, encoding="utf-8") as f:
            arp = parse_arp(f.read())
    except OSError:
        arp = {}
    stations = parse_stations(run(["iw", "dev", IFACE, "station", "dump"])) if iface_type == "AP" else []
    link = parse_link(run(["iw", "dev", IFACE, "link"])) if iface_type == "managed" else None
    return link_payload(client_ip, iface_type, stations, arp, link)


class LinkLog:
    """update(stations) -> the lines worth logging since the last look."""

    def __init__(self):
        self.seen = {}        # mac -> the station at the last line logged (or joined)
        self.last = {}        # mac -> the station at the last look (for the failed packets)

    def update(self, stations):
        lines, now = [], {s["mac"]: s for s in stations}
        name = lambda s: f"{s.get('ip') or '?'} ({s['mac']})"
        mbit = lambda s: f"{s['tx_mbit']:.0f}" if s.get("tx_mbit") is not None else "?"
        for mac, s in now.items():
            if mac not in self.seen:
                lines.append(f"WiFi: {name(s)} joined, link {mbit(s)} Mbit/s")
                self.seen[mac] = s
                continue
            was, prev = self.seen[mac], self.last.get(mac, s)
            sent = (s.get("tx_packets") or 0) - (prev.get("tx_packets") or 0)
            failed = (s.get("tx_failed") or 0) - (prev.get("tx_failed") or 0)
            a, b = was.get("tx_mbit"), s.get("tx_mbit")
            if a and b and (b <= a * BIG_DROP or b >= a / BIG_DROP):
                note = f", {failed} of the last {sent} packets failed" if sent > 0 and failed > sent * FAILED_NOTE else ""
                lines.append(f"WiFi: {name(s)} link {mbit(was)} -> {mbit(s)} Mbit/s{note}")
                self.seen[mac] = s
        for mac in list(self.seen):
            if mac not in now:
                lines.append(f"WiFi: {name(self.last.get(mac, self.seen[mac]))} left (last link {mbit(self.last.get(mac, self.seen[mac]))} Mbit/s)")
                del self.seen[mac]
        self.last = now
        return lines
