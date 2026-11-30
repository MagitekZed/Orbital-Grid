#!/bin/bash
# Download the raw data Orbital Grid is built from, into the folder given as $1:
#   $1/satcat.csv   the public satellite catalog (type, owner, launch date, site)
#   $1/gp/*.csv     current orbital elements, pulled by name searches (which together
#                   cover the whole catalog) plus named groups used to tag each object.
# CelesTrak updates every 2 hours and allows each query once per update, so run this
# at most every couple of hours. A full run makes about 60 requests and takes ~15 min.
set -u
D=$1; mkdir -p "$D/gp"
get() { # $1 = output file, $2 = URL
  [ -s "$1" ] && head -c 20 "$1" | grep -q OBJECT_NAME && return
  curl -sS -m 180 --retry 5 --retry-all-errors --retry-delay 4 "$2" -o "$1"
  echo "$(basename "$1"): $(wc -l < "$1") lines"; sleep 1
}
get "$D/satcat.csv" "https://celestrak.org/pub/satcat.csv"
for n in A E I O U Y DEB 'R%2FB' 0 1 2 3 4 5 6 7 8 9; do
  get "$D/gp/name_${n//%2F/_}.csv" "https://celestrak.org/NORAD/elements/gp.php?NAME=$n&FORMAT=CSV"
done
for g in stations visual weather resource sar science geodetic engineering education military radar cubesat amateur satnogs gnss gps-ops glo-ops galileo beidou sbas starlink oneweb kuiper qianfan hulianwang iridium-NEXT globalstar orbcomm intelsat ses eutelsat telesat other-comm x-comm planet spire tdrss geo argos dmc sarsat; do
  get "$D/gp/grp_$g.csv" "https://celestrak.org/NORAD/elements/gp.php?GROUP=$g&FORMAT=CSV"
done
