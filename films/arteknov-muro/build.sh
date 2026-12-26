#!/bin/sh
# Rebuilds out/arteknov-muro.mp4. Needs FFmpeg and: pip install numpy scipy skia-python uharfbuzz opencv-python-headless
set -e
cd "$(dirname "$0")"; mkdir -p out; PY=${PY:-python3}
$PY score.py out/score.wav
$PY film.py --movie out/picture.mp4
M=$(ffmpeg -hide_banner -i out/score.wav -af loudnorm=I=-14.5:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
v() { echo "$M" | sed -n "s/.*\"$1\" : \"\(.*\)\".*/\1/p"; }
ffmpeg -y -v error -i out/picture.mp4 -i out/score.wav -c:v copy -c:a aac -b:a 256k -ar 48000 -t 18 -movflags +faststart \
  -af "loudnorm=I=-14.5:TP=-1.5:LRA=11:measured_I=$(v input_i):measured_TP=$(v input_tp):measured_LRA=$(v input_lra):measured_thresh=$(v input_thresh):offset=$(v target_offset)" out/arteknov-muro.mp4
