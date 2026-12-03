#!/bin/sh
set -eu

_USER=$(id -u -n)

datadir="${HOME}/Docker/claude"
install -v -d -m 0750 "${datadir}"
install -v -d -m 0750 "${datadir}/config"
if ! test -s "${datadir}/claude.json"; then
	touch "${datadir}/claude.json"
fi

exec docker run -it --rm -u "${_USER}" \
	--name jrmsgit-site \
	--hostname jrmsgit.local \
	-e "TERM=${TERM}" \
	-v "${datadir}/config:/home/${_USER}/.claude" \
	-v "${datadir}/claude.json:/home/${_USER}/.claude.json" \
	-v "${PWD}:/opt/jrmsgit/site" \
	--workdir /opt/jrmsgit/site \
	-p 127.0.0.1:8045:8045 \
	jrmsgit/site
