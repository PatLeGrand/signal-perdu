#!/usr/bin/env bash
# Traite les enregistrements bruts selon la chaine figee de voix.json (ffmpeg + python3 pour lire le JSON).
set -euo pipefail
cd "$(dirname "$0")"
python3 - <<'P' | while IFS=$'\t' read -r src dst filtre; do
import json
d=json.load(open("voix.json"))
for s,o in d["repliques"].items():
    print(s, o, d["personnages"][s.split("/")[0]]["filtre_ffmpeg"], sep="\t")
P
  ffmpeg -nostdin -loglevel error -y -i "$src" -af "$filtre" -ac 1 -c:a pcm_s16le "$dst"
  echo "$dst"
done
