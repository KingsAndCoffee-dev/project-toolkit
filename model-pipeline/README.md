# GLB Model Pipeline

1. Decimate: `node decim.mjs <raw.glb> orig/<id>.glb 60000` (needs `npm i meshoptimizer`).
2. Smooth + repack: `OUT_DIR=out ITERS=0 FEAT=50 TOL=0 BN=8 VIT=40 SIGR=0.5 python3 smoothglb.py <id>`.
