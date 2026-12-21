#!/usr/bin/env python3
"""Merge PNOA MDT25 tiles into one 100 m DEM in EPSG:25829 (any input CRS is reprojected).
Usage: python3 -I tools/merge_dem.py OUT_DIR TILE.tif [TILE.tif ...]
Writes OUT_DIR/asturias_dem_100m.tif and coverage.png; prints coverage of the Asturias outline."""
import sys, os, json, numpy as np, rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_origin
from rasterio.features import rasterize
from pyproj import Transformer
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
out, tiles = sys.argv[1], sys.argv[2:]
res = 100
W, S, E, N = transform_bounds("EPSG:4326", "EPSG:25829", -7.30, 42.80, -4.40, 43.80)
x0, y1 = np.floor(W / res) * res, np.ceil(N / res) * res
w, h = int((E - x0) // res) + 1, int((y1 - S) // res) + 1
tr = from_origin(x0, y1, res, res)
A = np.full((h, w), np.nan, np.float32)
for f in tiles:
    with rasterio.open(f) as r:
        dst = np.full((h, w), np.nan, np.float32)
        reproject(rasterio.band(r, 1), dst, src_nodata=r.nodata, dst_nodata=np.nan, dst_transform=tr,
                  dst_crs="EPSG:25829", resampling=Resampling.average)
    m = ~np.isnan(dst); A[m] = dst[m]
os.makedirs(out, exist_ok=True)
with rasterio.open(f"{out}/asturias_dem_100m.tif", "w", driver="GTiff", height=h, width=w, count=1, dtype="float32",
                   crs="EPSG:25829", transform=tr, nodata=-9999, compress="deflate") as o:
    o.write(np.where(np.isnan(A), -9999, A).astype("float32"), 1)
here = os.path.dirname(os.path.abspath(__file__))
polys = json.load(open(os.path.join(here, "../data/raw/asturias_outline.geojson")))["features"][0]["geometry"]["coordinates"]
t = Transformer.from_crs(4326, 25829, always_xy=True)
shapes = [({"type": "Polygon", "coordinates": [[t.transform(x, y) for x, y in ring] for ring in p]}, 1) for p in polys]
land = rasterize(shapes, out_shape=(h, w), transform=tr, dtype="uint8").astype(bool)
cov = (~np.isnan(A) & land).sum() / land.sum()
print(f"tiles: {len(tiles)} | land px covered (generalised outline): {cov*100:.1f}% | elev {np.nanmin(A):.0f}..{np.nanmax(A):.0f} m")
fig, ax = plt.subplots(figsize=(12, 5), dpi=110)
ax.imshow(np.ma.masked_invalid(A), cmap="terrain", vmin=-50, vmax=2000)
ax.contour(land, levels=[.5], colors="k", linewidths=.5); ax.axis("off")
ax.set_title(f"DEM 100 m - {len(tiles)} tiles, {cov*100:.0f}% of Asturias land covered")
fig.savefig(f"{out}/coverage.png", bbox_inches="tight")
