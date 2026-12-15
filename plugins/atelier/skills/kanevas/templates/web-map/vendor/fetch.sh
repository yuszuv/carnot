#!/usr/bin/env bash
# Fetch the two JavaScript libraries of the viewer into this folder, at the versions and with the SHA-256 sums written below.
# Works in bash and in zsh (no arrays, no bash-only syntax). Needs curl and sha256sum (or shasum, or openssl).
#
#     bash vendor/fetch.sh            # from the project folder, or from anywhere: it works in the folder of this file
#
# A file whose sum does not match is thrown away and the script stops with exit 1: nothing unchecked stays here. A file that is
# here already with the right sum is left alone. The libraries are not part of this project (see README.md): keep them out of your commits.
# MAPLIBRE_VERSION, PMTILES_VERSION and the sums belong together: change all of them, and README.md, to update a library.
# The pmtiles package ships no licence file: its licence comes from the PMTiles repository, at the commit PMTILES_LICENCE_COMMIT.

MAPLIBRE_VERSION=5.24.2
PMTILES_VERSION=4.5.0
PMTILES_LICENCE_COMMIT=2a924423ca7db9a17157e5b17cb50437ac2c5f62
CDN="${VENDOR_CDN:-https://cdn.jsdelivr.net/npm}"      # VENDOR_CDN: another mirror of the npm packages (the tests use a local one)
GH_CDN="${VENDOR_GH_CDN:-https://cdn.jsdelivr.net/gh}" # VENDOR_GH_CDN: the same for files of a GitHub repository

here="$(cd "$(dirname "$0")" && pwd)" || exit 1

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d ' ' -f 1
  elif command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | cut -d ' ' -f 1
  else openssl dgst -sha256 "$1" | sed 's/^.*= //'
  fi
}

# fetch NAME URL SUM: download URL to NAME in this folder, unless NAME is there with SUM already
fetch() {
  name="$1"; url="$2"; sum="$3"
  if [ -f "$here/$name" ] && [ "$(sha256_of "$here/$name")" = "$sum" ]; then
    echo "ok       $name (already here)"
    return 0
  fi
  if ! curl -f -sS -L -o "$here/$name.part" "$url"; then
    rm -f "$here/$name.part"
    echo "FAILED   $name: cannot download $url" >&2
    return 1
  fi
  found="$(sha256_of "$here/$name.part")"
  if [ "$found" != "$sum" ]; then
    rm -f "$here/$name.part"
    echo "FAILED   $name: SHA-256 is $found, expected $sum" >&2
    return 1
  fi
  mv "$here/$name.part" "$here/$name"
  echo "fetched  $name"
}

failed=0
fetch maplibre-gl.js "$CDN/maplibre-gl@$MAPLIBRE_VERSION/dist/maplibre-gl.js" e9981d3455ab05bc493f11b7ec16148d4445335722dc1f48effb8abccf896db9 || failed=1
fetch maplibre-gl.css "$CDN/maplibre-gl@$MAPLIBRE_VERSION/dist/maplibre-gl.css" ab1e70d59ec40465bae7e7030da2f3ccf28133fd502e62bd598eefbadfd7a732 || failed=1
fetch LICENSE-maplibre-gl.txt "$CDN/maplibre-gl@$MAPLIBRE_VERSION/LICENSE.txt" ee5fc05a0677eaf69601d2c7db0d9ecd6cc27c3abc1d0733bc9ed34707cf8ef2 || failed=1
fetch pmtiles.js "$CDN/pmtiles@$PMTILES_VERSION/dist/pmtiles.js" caf981bc46f6327ee7e65d5dc964d89d38a69f60edca2bd4c5c890c21b554c6c || failed=1
fetch LICENSE-pmtiles.txt "$GH_CDN/protomaps/PMTiles@$PMTILES_LICENCE_COMMIT/LICENSE" 0371c38f338835f7fc13ed71176f3d92144e22c8b736a31cced57adbbeb647b3 || failed=1
exit $failed
