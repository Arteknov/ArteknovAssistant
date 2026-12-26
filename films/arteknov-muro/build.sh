#!/bin/sh
# Rebuilds out/arteknov-muro.mp4, or the 1080x1920 out/arteknov-muro-reel.mp4 with: ./build.sh --vertical
# Needs FFmpeg and: pip install numpy scipy skia-python uharfbuzz opencv-python-headless
set -e
cd "$(dirname "$0")"; mkdir -p out; PY=${PY:-python3}
NAME=arteknov-muro; PIC=out/picture.mp4
[ "$1" = "--vertical" ] && NAME=arteknov-muro-reel && PIC=out/picture-reel.mp4
$PY score.py out/score.wav
$PY film.py --movie $PIC $1
M=$(ffmpeg -hide_banner -i out/score.wav -af loudnorm=I=-14.5:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
v() { echo "$M" | sed -n "s/.*\"$1\" : \"\(.*\)\".*/\1/p"; }
ffmpeg -y -v error -i $PIC -i out/score.wav -c:v copy -c:a aac -b:a 256k -ar 48000 -t 18 -movflags +faststart \
  -af "loudnorm=I=-14.5:TP=-1.5:LRA=11:measured_I=$(v input_i):measured_TP=$(v input_tp):measured_LRA=$(v input_lra):measured_thresh=$(v input_thresh):offset=$(v target_offset)" out/$NAME.mp4
