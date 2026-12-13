#!/bin/bash
# Runs the whole-image sweep (sweep-inside.sh) in a KantanOS image. Run as root in the build distro.
#   bash tools/scenarios/sweep.sh [IMAGE]     (default localhost/kantanos-test:latest)
HERE="$(cd "$(dirname "$0")" && pwd)"
IMG=${1:-localhost/kantanos-test:latest}
sed 's/\r$//' "$HERE/sweep-inside.sh" > /tmp/sweep-inside.sh
podman run --rm -v /tmp/sweep-inside.sh:/sweep.sh:ro --entrypoint bash "$IMG" /sweep.sh
