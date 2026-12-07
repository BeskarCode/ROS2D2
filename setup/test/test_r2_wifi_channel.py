# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# python -m pytest setup/test
import importlib.machinery
import importlib.util
import os

HERE = os.path.dirname(__file__)
_loader = importlib.machinery.SourceFileLoader("r2_wifi_channel", os.path.join(HERE, "..", "r2-wifi-channel"))
_spec = importlib.util.spec_from_loader("r2_wifi_channel", _loader)
w = importlib.util.module_from_spec(_spec)
_loader.exec_module(w)

SCAN = """BSS 9c:53:22:0b:e0:8e(on wlan0)
\tfreq: 2432
\tsignal: -38.00 dBm
\tSSID: wifi
BSS a2:53:22:0b:e0:e6(on wlan0)
\tfreq: 2432.0
\tsignal: -45.00 dBm
\tSSID: wifiguest
BSS 9c:53:22:0b:e0:8f(on wlan0)
\tfreq: 5180
\tsignal: -40.00 dBm
\tSSID: wifi
BSS cc:ed:dc:64:fd:86(on wlan0)
\tfreq: 2462
\tsignal: -80.00 dBm
\tSSID: MOVISTAR_FD84
BSS 1c:e8:9e:c7:e3:1b(on wlan0)
\tfreq: 2412
\tsignal: -50.00 dBm
\tSSID: Samsung Fridge
"""


def test_parse_keeps_only_2_4_ghz():
    nets = w.parse_scan(SCAN)
    assert [(n["ssid"], n["channel"], n["dbm"]) for n in nets] == [
        ("wifi", 5, -38.0), ("wifiguest", 5, -45.0), ("MOVISTAR_FD84", 11, -80.0), ("Samsung Fridge", 1, -50.0)]


def test_the_home_mesh_on_5_rules_out_6_and_13_beats_the_weak_neighbour_on_11():
    # a strong mesh on 5 (overlaps 6 almost fully, and 1 a little), a fridge on 1, a weak one on 11
    # (13 only gets part of the one on 11)
    sc = w.scores(w.parse_scan(SCAN))
    assert w.best(sc) == 13
    assert sc[6] > sc[1] > sc[11] > sc[13]


def test_own_ap_and_far_channels_do_not_count():
    nets = [{"ssid": "R2D2", "channel": 6, "dbm": -20.0}, {"ssid": "x", "channel": 1, "dbm": -60.0}]
    sc = w.scores(nets, own_ssid="R2D2")
    assert sc[6] == 0 and sc[11] == 0 and sc[13] == 0 and sc[1] > 0
    assert w.best(sc) == 6           # a tie between 6 and 11: the lower one


def test_nothing_around_keeps_1():
    assert w.best(w.scores([])) == 1


def test_conf_channel_is_replaced_or_added():
    conf = "interface=wlan0\nssid=R2D2\nchannel=6\nieee80211n=1\n"
    assert w.current(conf) == 6 and w.own_ssid(conf) == "R2D2"
    assert "channel=11\n" in w.set_channel(conf, 11) and "channel=6" not in w.set_channel(conf, 11)
    assert w.set_channel("ssid=R2D2\n", 1).endswith("channel=1\n")


TODAY = [  # 2026-12-07, scanned from the Pi: the AP on 1 lost 25-42 % of the camera's pings
    {"ssid": "Samsung", "channel": 1, "dbm": -60.0}, {"ssid": "vodafone", "channel": 2, "dbm": -81.0},
    {"ssid": "AP-WH3E", "channel": 4, "dbm": -69.0}, {"ssid": "wifiguest", "channel": 7, "dbm": -35.0},
    {"ssid": "wifiguest", "channel": 7, "dbm": -50.0}, {"ssid": "SUN2000", "channel": 10, "dbm": -71.0},
    {"ssid": "MOVISTAR", "channel": 11, "dbm": -81.0}]


def test_13_is_a_candidate_and_wins_when_the_low_channels_are_busy():
    sc = w.scores(TODAY)
    assert set(sc) == {1, 6, 11, 13}
    assert w.best(sc) == 13
    assert sc[6] > sc[11] > sc[1] > sc[13]


def test_country_ie_is_added_once():
    conf = "interface=wlan0\ncountry_code=ES\nssid=R2D2\nchannel=1\n"
    out = w.with_country_ie(conf)
    assert "country_code=ES\nieee80211d=1\n" in out
    assert w.with_country_ie(out) == out
    assert w.with_country_ie("country_code=ES\nieee80211d=0\n") == "country_code=ES\nieee80211d=1\n"
    assert w.with_country_ie("ssid=R2D2\n") == "ssid=R2D2\n"     # no country: leave it alone


def test_joined_scans_count_each_network_once_at_its_strongest():
    other = SCAN.replace("-50.00 dBm", "-44.00 dBm").replace("BSS 9c:53:22:0b:e0:8e(on wlan0)\n\tfreq: 2432\n\tsignal: -38.00 dBm\n\tSSID: wifi\n", "")
    nets = w.parse_scan(SCAN + "\n" + other)
    assert len(nets) == 4
    assert {n["ssid"]: n["dbm"] for n in nets}["Samsung Fridge"] == -44.0
    # a network that only the first scan saw still counts
    assert any(n["ssid"] == "wifi" for n in nets)


def test_parse_ping():
    out = ("--- 10.42.0.61 ping statistics ---\n100 packets transmitted, 71 received, 29% packet loss, time 20053ms\n"
           "rtt min/avg/max/mdev = 1.265/16.031/44.695/13.166 ms\n")
    assert w.parse_ping(out) == (29.0, 16.031)
    assert w.parse_ping("5 packets transmitted, 0 received, 100% packet loss, time 4000ms\n") == (100.0, None)
    assert w.parse_ping("") == (100.0, None)


def test_own_devices_are_the_fixed_addresses_on_r2s_wifi():
    dump = "Station 8c:fd:49:00:8c:74 (on wlan0)\n\tinactive time:\t0 ms\nStation f8:34:41:d0:4c:b8 (on wlan0)\n"
    neigh = ("10.42.0.61 lladdr 8c:fd:49:00:8c:74 REACHABLE\n"
             "10.42.0.31 lladdr f8:34:41:d0:4c:b8 STALE\n"          # a phone: pool address
             "10.42.0.62 lladdr 00:11:22:33:44:55 STALE\n"          # fixed, but not on the WiFi now
             "10.42.0.70 FAILED\n")
    assert w.stations(dump) == ["8c:fd:49:00:8c:74", "f8:34:41:d0:4c:b8"]
    assert w.own_devices(neigh, w.stations(dump)) == ["10.42.0.61"]


def test_choose_least_loss_then_quickest_then_lower():
    r = {1: {"loss": 29.0, "ms": 16.0}, 6: {"loss": 0.0, "ms": 5.0}, 11: {"loss": 0.0, "ms": 3.9},
         13: {"loss": 0.0, "ms": 3.9}}
    assert w.choose(r) == 11
    assert w.choose({1: {"loss": 100.0, "ms": None}, 13: {"loss": 2.0, "ms": None}}) == 13


def test_pick_uses_the_channel_being_tried_then_the_measured_one(tmp_path, monkeypatch):
    conf = tmp_path / "hostapd.conf"
    conf.write_text("interface=wlan0\ncountry_code=ES\nssid=R2D2\nchannel=1\n")
    monkeypatch.setattr(w, "CONF", str(conf))
    monkeypatch.setattr(w, "STATE", str(tmp_path / "state.json"))
    monkeypatch.setattr(w, "TRY", str(tmp_path / "try"))
    monkeypatch.setattr(w, "TUNED", str(tmp_path / "tuned.json"))
    monkeypatch.setattr(w, "scan", lambda: (_ for _ in ()).throw(AssertionError("no scan when forced")))
    (tmp_path / "tuned.json").write_text('{"channel": 13}')
    assert w.pick() == 0 and "channel=13\n" in conf.read_text() and "ieee80211d=1" in conf.read_text()
    (tmp_path / "try").write_text("6")
    assert w.pick() == 0 and "channel=6\n" in conf.read_text()
    (tmp_path / "try").write_text("7")             # not a candidate: falls back to the measured one
    assert w.forced_channel() == (13, "measured")


def test_channel_of():
    assert w.channel_of(2412) == 1 and w.channel_of(2437) == 6 and w.channel_of(2462) == 11
    assert w.channel_of(2484) == 14 and w.channel_of(5180) is None
