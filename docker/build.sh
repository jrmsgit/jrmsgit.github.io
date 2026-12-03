#!/bin/sh
set -eu

_USER=$(id -u -n)

exec docker build --rm \
	--build-arg "DEVEL_USER=${_USER}" \
	-t jrmsgit/site .
