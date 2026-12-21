---
name: gimp-2-10-superpixel-clusters
description: Segments the active layer into superpixel clusters with Simple Linear Iterative Clustering. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns Visible text after the filter is applied.
---

# Gimp 2 10 Superpixel Clusters

Segments the active layer into superpixel clusters with Simple Linear Iterative Clustering. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_superpixel_clusters` on the `nightskill-gimp-2-10` MCP server
(`region_size`: Size of a region side, e.g. 32; `cluster_size`: Cluster size, e.g. 20; `iterations`: Number of iterations, e.g. 1).
It returns: Visible text after the filter is applied

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Artistic'
3. Click menu item 'Simple Linear Iterative Clustering...'
4. Type `{region_size}` into spin button 'Size of a region side' (replacing its content)
5. Press `Tab`
6. Type `{cluster_size}` into spin button 'Cluster size' (replacing its content)
7. Press `Tab`
8. Type `{iterations}` into spin button 'Number of iterations' (replacing its content)
9. Press `Tab`
10. Click push button 'OK'
11. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
