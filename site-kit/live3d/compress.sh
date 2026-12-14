#!/bin/sh
# Shrink .glb models for the web and make file:// copies for local mockups.
#   sh compress.sh <folder with source .glb files> <output folder>
# Typical result: 5–10x smaller (meshopt geometry, 512px WebP textures). Animations are kept.
set -eu
SRC=${1:?source folder}; OUT=${2:?output folder}
HERE=$(cd "$(dirname "$0")" && pwd); GT="$HERE/node_modules/.bin/gltf-transform"
[ -x "$GT" ] || { echo "Run 'npm install' in $HERE first."; exit 1; }
mkdir -p "$OUT"
for f in "$SRC"/*.glb; do
  id=$(basename "$f" .glb)
  "$GT" optimize "$f" "$OUT/$id.glb" --compress meshopt --texture-compress webp --texture-size 512 --simplify false >/dev/null
  # base64 copy: lets live3d.js load models when the page is opened straight from disk
  { printf '(window.LIVE3D_GLB=window.LIVE3D_GLB||{})["%s"]="' "$id"; base64 < "$OUT/$id.glb" | tr -d '\n'; printf '";\n'; } > "$OUT/$id.glb.js"
  echo "$id: $(wc -c < "$f") -> $(wc -c < "$OUT/$id.glb") bytes"
done
