# What changed, 31 December 2026

| File | Change |
| --- | --- |
| `build.py` | Added private unlisted route `/appr/priyanka/2026-rewind/` with `noindex, nofollow` and WebP/video bundling; main site untouched |
| `assets/rewind.css` | New isolated stylesheet for the 2026 rewind page (zero impact on main gallery styles) |
| `rewind/` | New media folder containing the 4 candid exhibits (3 photos + 1 video + poster) and the 5th approved photo |
| `publish.sh` | Preserves both `paintings/` and `rewind/` when updating from a fresh folder, and prints the live rewind URL after deploy |

---

# What changed, 29 December 2026

| File | Change |
| --- | --- |
| `assets/paint.js` | New. The living paint: a brush engine that blends colour and builds gold-edged texture, lit by the cursor. No libraries |
| `assets/site.js` | Rewritten. Scroll story, 3D canvases, room zoom, making-of wipe, commission maker |
| `assets/style.css` | Rewritten. Dark, full-screen design with the hushArts lettering |
| `build.py` | Rewritten pages. Reads style, story and paint colours for each painting |
| `paintings/` | New. Afterglow, Velvet Ember, Gilded Tide, Emerald Veil, each with a photo and a story |
| `making/` | New. Four pictures of Velvet Ember being painted |
| `publish.sh` | Can now update the existing GitHub site from a fresh folder, and keeps paintings added on github.com |
| `site.json` | New `promises` list, empty for now |
| `assets/share.jpg` | New picture for link previews |
| `README.md` | Updated instructions |
| `assets/sun-*.webp` | Removed. The old plaster hero |
