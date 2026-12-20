# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""How good each device's WiFi link with the Pi is. In AP mode the Pi 4's driver (brcmfmac) gives no
signal in dBm per device, only the link's bitrate and the packets that failed: the bitrate drops on
its own as the signal weakens."""
from r2_web.wifi_link import LinkLog, link_payload, parse_arp, parse_link, parse_stations

DUMP = """Station f8:34:41:d0:4c:b8 (on wlan0)
\tauthorized:\tyes
\tinactive time:\t0 ms
\ttx packets:\t1186
\ttx failed:\t4
\ttx bitrate:\t72.2 MBit/s
\trx bitrate:\t65.0 MBit/s
\tconnected time:\t338 seconds
Station aa:bb:cc:dd:ee:01 (on wlan0)
\tinactive time:\t1500 ms
\ttx packets:\t50
\ttx failed:\t10
\ttx bitrate:\t6.5 MBit/s MCS 0
\tsignal:  \t-78 [-78] dBm
"""
ARP = """IP address       HW type     Flags       HW address            Mask     Device
10.42.0.31       0x1         0x2         f8:34:41:d0:4c:b8     *        wlan0
10.42.0.61       0x1         0x2         aa:bb:cc:dd:ee:01     *        wlan0
10.42.0.99       0x1         0x0         00:00:00:00:00:00     *        wlan0
"""


def test_parse_stations():
    s = parse_stations(DUMP)
    assert [x["mac"] for x in s] == ["f8:34:41:d0:4c:b8", "aa:bb:cc:dd:ee:01"]
    assert s[0]["tx_mbit"] == 72.2 and s[0]["rx_mbit"] == 65.0 and s[0]["signal_dbm"] is None
    assert s[0]["tx_packets"] == 1186 and s[0]["tx_failed"] == 4 and s[0]["inactive_ms"] == 0
    assert s[1]["signal_dbm"] == -78 and s[1]["tx_mbit"] == 6.5


def test_parse_arp_skips_incomplete_entries():
    assert parse_arp(ARP) == {"10.42.0.31": "f8:34:41:d0:4c:b8", "10.42.0.61": "aa:bb:cc:dd:ee:01"}


def test_parse_link_as_a_client():
    assert parse_link("Not connected.") is None
    text = "Connected to 11:22:33:44:55:66 (on wlan0)\n\tSSID: casa\n\tsignal: -61 dBm\n\ttx bitrate: 86.7 MBit/s\n"
    assert parse_link(text) == {"ssid": "casa", "signal_dbm": -61, "tx_mbit": 86.7}


def test_payload_names_the_asking_browser():
    p = link_payload("10.42.0.31", "AP", parse_stations(DUMP), parse_arp(ARP), None)
    assert p["mode"] == "ap" and p["you"]["mac"] == "f8:34:41:d0:4c:b8" and p["you"]["ip"] == "10.42.0.31"
    assert [s["ip"] for s in p["stations"]] == ["10.42.0.31", "10.42.0.61"]


def test_payload_by_cable_has_no_you():
    p = link_payload("192.168.68.111", "AP", parse_stations(DUMP), parse_arp(ARP), None)
    assert p["you"] is None and len(p["stations"]) == 2


def test_payload_as_a_client_is_the_pis_own_link():
    link = {"ssid": "casa", "signal_dbm": -61, "tx_mbit": 86.7}
    p = link_payload("192.168.68.111", "managed", [], {}, link)
    assert p["mode"] == "client" and p["link"] == link and p["you"] is None


def test_log_says_who_came_who_left_and_big_changes_only():
    log = LinkLog()
    a = {"mac": "m1", "ip": "10.42.0.31", "tx_mbit": 72.2, "tx_packets": 100, "tx_failed": 0, "signal_dbm": None}
    assert log.update([a]) == ["WiFi: 10.42.0.31 (m1) joined, link 72 Mbit/s"]
    assert log.update([dict(a, tx_mbit=65.0, tx_packets=200)]) == []                 # small change: quiet
    lines = log.update([dict(a, tx_mbit=13.0, tx_packets=300, tx_failed=20)])
    assert lines == ["WiFi: 10.42.0.31 (m1) link 72 -> 13 Mbit/s, 20 of the last 100 packets failed"]
    assert log.update([]) == ["WiFi: 10.42.0.31 (m1) left (last link 13 Mbit/s)"]
