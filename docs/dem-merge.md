# Merging the DEM tiles

```
gdalinfo tile1.tif | head -30        # check CRS (Asturias straddles UTM zones 29/30) and pixel size
gdalwarp -t_srs EPSG:25830 -tr 100 100 -r bilinear \
  -te_srs EPSG:4326 -te -7.3 42.8 -4.4 43.8 \
  -dstnodata -9999 -co COMPRESS=DEFLATE -co TILED=YES \
  *.tif asturias_dem_100m.tif
```
gdalwarp mosaics and reprojects in one step. QGIS alternative: Raster > Miscellaneous > Build Virtual Raster, then
Raster > Extraction > Clip Raster by Extent, then Export. Treat elevation <= 0 as sea.
