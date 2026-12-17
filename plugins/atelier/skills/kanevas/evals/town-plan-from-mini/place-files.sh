#!/usr/bin/env bash
# The same run folder as sheet-from-mini (the mini fixture, its GeoPackage, the file of hand work): one source, no copy to drift.
exec "$(cd "$(dirname "$0")" && pwd)/../sheet-from-mini/place-files.sh"
