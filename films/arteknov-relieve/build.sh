#!/bin/sh
# ./build.sh v (reel 1080x1920)  ·  ./build.sh h (1920x1080)
# Necesita Node con Playwright y Chromium, FFmpeg y Python con numpy y scipy.
set -e
cd "$(dirname "$0")"; mkdir -p out; F=${1:-v}; PY=${PY:-python3}
[ "$F" = v ] && N=arteknov-relieve-reel || N=arteknov-relieve
$PY musica.py out/musica-$F.wav
node render.js $F out/imagen-$F.mp4 ${FPS:-30}
G=$(ffmpeg -hide_banner -i out/musica-$F.wav -af ebur128=peak=true -f null - 2>&1 | awk '/ I:/{i=$2} /Peak:/{p=$2} END{g=-14.5-i; m=-1.8-p; print (g<m)?g:m}')
ffmpeg -y -v error -i out/imagen-$F.mp4 -i out/musica-$F.wav -c:v copy -af "volume=${G}dB" -c:a aac -b:a 256k -ar 48000 -t 20 -movflags +faststart out/$N.mp4
