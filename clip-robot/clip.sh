#!/usr/bin/env bash
# Usage: clip.sh links.txt out_dir [seconds]
# For each link: download, take the first N seconds (default 14), strip audio,
# crop/pad to 1080x1920, save clip + caption/metadata JSON.
set -uo pipefail
links="$1"; out="$2"; secs="${3:-14}"
mkdir -p "$out"
grep -vE '^\s*(#|$)' "$links" | while read -r url; do
  id=$(printf '%s' "$url" | sha1sum | cut -c1-10)
  [ -f "$out/$id.mp4" ] && { echo "skip $id (done)"; continue; }
  tmp=$(mktemp -d)
  if ! yt-dlp -q --no-playlist -f "bv*+ba/b" --merge-output-format mp4 \
       --write-info-json -o "$tmp/src.%(ext)s" "$url"; then
    echo "FAILED $url" | tee -a "$out/failed.txt"; rm -rf "$tmp"; continue
  fi
  ffmpeg -nostdin -loglevel error -y -i "$tmp/src.mp4" -t "$secs" -an \
    -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,fps=30" \
    -c:v libx264 -preset veryfast -crf 23 -movflags +faststart "$out/$id.mp4"
  ffmpeg -nostdin -loglevel error -y -ss 2 -i "$out/$id.mp4" -frames:v 1 -vf scale=540:-2 "$out/$id.jpg"
  jq --arg url "$url" --arg id "$id" '{id:$id, source:$url, title, description, uploader, duration, webpage_url}' \
    "$tmp/src.info.json" > "$out/$id.json"
  echo "ok $id <- $url"; rm -rf "$tmp"
done
