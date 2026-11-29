# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from r2_web.domecam_ota import DomecamOta, base_url, check_image

P4_IMAGE = bytes([0xE9, 5, 2, 0x4F]) + bytes(8) + (18).to_bytes(2, "little") + bytes(100)


def test_check_image():
    assert check_image(P4_IMAGE) is None
    assert "empty" in check_image(b"")
    assert "not an ESP32 firmware" in check_image(b"PK\x03\x04" + bytes(40))
    s3 = bytes([0xE9, 5, 2, 0x4F]) + bytes(8) + (9).to_bytes(2, "little") + bytes(100)
    assert "ESP32-P4" in check_image(s3)
    assert "too big" in check_image(P4_IMAGE + bytes(9 * 1024 * 1024))


def test_base_url_from_the_stream_source():
    assert base_url("http://10.42.0.61:81/stream") == "http://10.42.0.61"
    assert base_url("/dev/video0") is None and base_url(None) is None


class Cam:
    """A pretend camera: answers /status, takes /ota, restarts into the other partition."""

    def __init__(self, app="ota_0", ota=True, board="esp32p4", confirm=True, answer=(200, "OK, restarting")):
        self.app, self.ota, self.board, self.confirm, self.answer = app, ota, board, confirm, answer
        self.sent, self.polls, self.restarted = None, 0, False

    def fetch(self, url):
        assert url == "http://cam/status"
        if self.restarted:
            self.polls += 1
            if self.polls == 1:
                raise OSError("restarting")
        s = {"board": self.board, "built": "new" if self.restarted else "old"}
        if self.ota:
            s["app"] = self.app
            s["app_pending"] = 0 if (not self.restarted or self.confirm) else 1
        return s

    def post(self, url, data):
        assert url == "http://cam/ota"
        self.sent = data
        if self.answer[0] == 200:
            self.restarted = True
            self.app = "ota_1" if self.app == "ota_0" else "ota_0"
        return self.answer


def job(cam, autonomous=False, wait_s=10):
    return DomecamOta(fetch=cam.fetch, post=cam.post, autonomous=lambda: autonomous, sleep=lambda s: None,
                      clock=iter(range(0, 1000)).__next__, wait_s=wait_s)


def test_update_goes_to_the_other_partition_and_is_confirmed():
    cam = Cam()
    j = job(cam)
    assert j.start("cam1", "http://cam", P4_IMAGE) == "ok"
    j.wait(5)
    st = j.status()
    assert st["state"] == "done", st
    assert cam.sent == P4_IMAGE
    assert st["camera"] == "cam1" and st["before"] == {"app": "ota_0", "built": "old"}
    assert st["after"] == {"app": "ota_1", "built": "new"}


def test_a_bad_file_is_refused_before_anything_is_sent():
    cam = Cam()
    j = job(cam)
    res = j.start("cam1", "http://cam", b"hello")
    assert "not an ESP32 firmware" in res
    assert cam.sent is None and j.status()["state"] == "idle"


def test_blocked_while_an_automatic_mode_drives():
    cam = Cam()
    assert job(cam, autonomous=True).start("cam1", "http://cam", P4_IMAGE) == "blocked"
    assert cam.sent is None


def test_a_camera_without_ota_says_flash_it_by_usb_once():
    cam = Cam(ota=False)
    j = job(cam)
    j.start("cam1", "http://cam", P4_IMAGE)
    j.wait(5)
    st = j.status()
    assert st["state"] == "failed" and "USB" in st["error"] and cam.sent is None


def test_not_a_p4_camera():
    cam = Cam(board="esp32s3")
    j = job(cam)
    j.start("cam1", "http://cam", P4_IMAGE)
    j.wait(5)
    assert j.status()["state"] == "failed" and "ESP32-P4" in j.status()["error"] and cam.sent is None


def test_the_camera_refuses_the_image():
    cam = Cam(answer=(400, "bad firmware image"))
    j = job(cam)
    j.start("cam1", "http://cam", P4_IMAGE)
    j.wait(5)
    st = j.status()
    assert st["state"] == "failed" and "bad firmware image" in st["error"]


def test_not_confirmed_in_time_says_it_goes_back_by_itself():
    cam = Cam(confirm=False)
    j = job(cam, wait_s=10)
    j.start("cam1", "http://cam", P4_IMAGE)
    j.wait(5)
    st = j.status()
    assert st["state"] == "failed" and "goes back" in st["error"]


def test_one_update_at_a_time():
    cam = Cam()
    j = job(cam)
    j.state = "sending"
    assert j.start("cam1", "http://cam", P4_IMAGE) == "busy"
