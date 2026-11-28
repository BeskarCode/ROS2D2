# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""What the follow node feeds Comer (ROS-free): the dome camera's faces as come_core wants them."""

from r2_dome_tracker.control import bearing_deg, face_error


def faces_from_msg(msg, t, width, height, yaw_deg, hfov_deg, dome_deg):
    """Detection2DArray (faces of one dome camera) -> [(t, bearing_deg, size, frontal, cx, cy)].
    bearing_deg from the body's front, + = right: the dome estimate plus the camera's own bearing.
    size, cx, cy are fractions of the picture's width / height. frontal: True when the face has
    the "frontal" hypothesis, None with "frontal_unknown" (the camera does not say), else False.
    Nothing without the picture's size."""
    if not width or not height:
        return []
    out = []
    for d in msg.detections:
        ids = [r.hypothesis.class_id for r in d.results]
        if ids and ids[0] != "face":
            continue
        frontal = True if "frontal" in ids else (None if "frontal_unknown" in ids else False)
        cx, cy = d.bbox.center.position.x, d.bbox.center.position.y
        out.append((t, dome_deg + bearing_deg(face_error(cx, width), yaw_deg, hfov_deg),
                    d.bbox.size_x / width, frontal, cx / width, cy / height))
    return out


DOME_STALE = 1.0    # s: /dome/angle_estimate older than this (the dome tracker stopped) is not trusted


def faces_for_comer(faces, dome_at, now):
    """(faces, why): the faces to give Comer, and why none if the dome angle is too old (or never
    came): their bearing is the dome angle plus the camera's, so without it they point nowhere."""
    if dome_at is None or now - dome_at > DOME_STALE:
        return [], "no dome angle"
    return faces, None
