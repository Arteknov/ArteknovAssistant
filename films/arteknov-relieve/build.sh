#!/bin/sh
# ./build.sh v (reel 1080x1920)  ·  ./build.sh h (1920x1080)
# Necesita Node con Playwright y Chromium, FFmpeg y Python con numpy y scipy.
set -e
cd "$(dirname "$0")"; mkdir -p out; F=${1:-v}; PY=${PY:-python3}
[ "$F" = v ] && N=arteknov-relieve-reel || N=arteknov-relieve
$PY musica.py out/musica-$F.wav
[ -n "$SOLO_AUDIO" ] || node render.js $F out/imagen-$F.mp4 ${FPS:-30}
# limitador a 192 kHz para que los picos queden bajo -1 dBTP también después de AAC
ffmpeg -y -v error -i out/musica-$F.wav -af "volume=${GAN:-2}dB,aresample=192000,alimiter=limit=0.74:attack=2:release=60:level=0,volume=-1.8dB,aresample=48000" out/master-$F.wav
ffmpeg -y -v error -i out/imagen-$F.mp4 -i out/master-$F.wav -c:v libx264 -preset medium -crf 21 -maxrate 18M -bufsize 36M -c:a aac -b:a 256k -t 20 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -movflags +faststart out/$N.mp4
