#!/bin/sh
# The hero's background for the web, from the rendered frames: the intro (played once) and the loop.
# src/hero/loop-source.js chains them, so both must be encoded the same way (same size, no B-frames, fragmented).
#   sh tools/hero_web.sh                                   # the validated 960x540 test
#   sh tools/hero_web.sh final_intro final_loop            # the Full HD render, once all its frames are there
#   sh tools/hero_web.sh - final_loop                      # the loop only (- : leave the intro as it is)
set -e
cd "$(dirname "$0")/.."
RAW=captures/raw/boucle
INTRO=${1:-intro_v7}; LOOP=${2:-loop_v2}
check() {
  n=$(find "$RAW/$1" -name 'f*.png' | wc -l | tr -d ' ')
  [ "$n" = "$2" ] || { echo "$1: $n images sur $2, rien n'est encodé" >&2; exit 1; }
}
encode() {  # folder, first frame, output
  ffmpeg -v error -y -framerate 24 -start_number "$2" -i "$RAW/$1/f%04d.png" \
    -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" \
    -c:v libx264 -preset slow -crf 17 -profile:v high -level 4.0 -bf 0 -g 48 \
    -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
    -movflags +frag_keyframe+empty_moov+default_base_moof "public/film/$3"
}
[ "$INTRO" = - ] || check "$INTRO" 102; check "$LOOP" 240
[ "$INTRO" = - ] || encode "$INTRO" 139 hero-intro.mp4
encode "$LOOP" 1 hero-loop.mp4
ls -lh public/film/hero-*.mp4
