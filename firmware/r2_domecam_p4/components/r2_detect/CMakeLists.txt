# Plain C, no ESP-IDF dependencies: also built on the PC by test/cbuild.py
idf_component_register(SRCS "color_detect.c" "faces_line.c" "face_pose.c" "hand_crop.c" "face_tiles.c" INCLUDE_DIRS ".")
