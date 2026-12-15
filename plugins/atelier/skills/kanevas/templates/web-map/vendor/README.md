# vendor: the libraries of the viewer

`index.html` loads these files from this folder. They are not part of the project: run `bash vendor/fetch.sh` once (or `make vendor`) and
they are downloaded, and each one is checked against a SHA-256 sum that is written in `fetch.sh`. Keep them out of your commits
(`vendor/*.js`, `vendor/*.css` and `vendor/LICENSE-*` in your `.gitignore`), or commit them if you want the project to run without a
download: the licences allow both.

| file | library | version | licence |
|---|---|---|---|
| `maplibre-gl.js`, `maplibre-gl.css` | MapLibre GL JS | 5.24.2 | BSD-3-Clause |
| `pmtiles.js` | PMTiles for JavaScript (`pmtiles`) | 4.5.0 | BSD-3-Clause |

- **Licence:** both are BSD-3-Clause. `LICENSE-maplibre-gl.txt` and `LICENSE-pmtiles.txt` (fetched with them) hold the texts; keep
  them next to the libraries when you publish the map. The `pmtiles` package ships no licence file, so `fetch.sh` takes it from the
  PMTiles repository at a fixed commit (`PMTILES_LICENCE_COMMIT`), checked against its SHA-256 like the libraries.
- **MapLibre 5 is the line with a plain script (UMD):** from version 6 on the library is an ES module (`maplibre-gl.mjs`), which
  `index.html` does not load. To update inside version 5, change the version and the sums in `fetch.sh` and the table above.
- **Update:** change `MAPLIBRE_VERSION` or `PMTILES_VERSION` in `fetch.sh`, download the new files once, read their SHA-256
  (`sha256sum vendor/*.js`), write the new sums into `fetch.sh`, delete the old files and run `fetch.sh` again.
- **Offline:** once fetched, the viewer needs no network: `index.html` names no address outside this folder.
