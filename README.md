# Koordinat Yazdır

Generate a coordinate table and matching numbered markers for selected line and polygon features in QGIS 3.44. The plugin runs locally and needs no extra packages. The interface follows the QGIS locale (Turkish or English fallback).

## Quick start

1. Use Plugins > Manage and Install Plugins > Install from ZIP. Choose the release ZIP without extracting it. Enable Koordinat Yazdır.
2. Select one or more features on the active line or polygon layer. Open Vector > Koordinat Yazdır > Koordinat Yazdır or use the toolbar icon.
3. Review all numbered vertices in the source CRS. Copy the table or add a temporary labeled layer. Save that layer separately to persist it.
4. Click Export, select the output CRS and press PDF, Excel or CSV. Confirm the file name. The preview and subsequent point layers use the chosen CRS. Coordinates use seven decimals for geographic output and three for projected output. CSV uses UTF-8, semicolons and decimal points. Keep the proposed CRS suffix in the CSV filename.

## Reading the table

No, X, Y and distance to the next vertex in metres are shown in source feature ID order. Polygon closure is measured once. All parts and holes are included, with measurements kept separate. Line endpoints have a blank distance. Projected output uses grid distances and geographic output uses ellipsoidal distances. Only XY is used. Empty geometries, curved features and invalid polygons stop processing. All rows are processed in memory. Excel supports up to 1,048,575 data rows.

## Development

Tested with QGIS 3.44.15 on Windows. Run tests with the QGIS Python environment. No QGIS 4 compatibility claim. Independently implemented after reviewing the workflow of Ian Lebedev's [Coord List](https://github.com/inouterer/coord_list). The integrated preview, batch selection, ring-aware measurements and export workflow extend that use case. Developed with AI assistance.

Copyright Bilgehan Çetinkaya. Distributed under GNU GPL version 2 or later. See LICENSE.
