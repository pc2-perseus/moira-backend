#!/bin/sh
set -eu

dbmate --no-dump-schema up
exec "$@"
