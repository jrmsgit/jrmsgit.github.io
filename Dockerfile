FROM jrmsdev/claude

LABEL maintainer="Jeremías Casteglione <jrmsdev@gmail.com>"
LABEL version="261203"

ENV JRMSGIT_UPDATE=261203

USER root:root
WORKDIR /root

ENV USER=root
ENV HOME=/root

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get clean \
	&& apt-get update -yy \
	&& apt-get dist-upgrade -yy --purge \
	&& apt-get install -yy --no-install-recommends npm \
	&& apt-get clean \
	&& apt-get autoremove -yy --purge \
	&& rm -rf /var/lib/apt/lists/* \
		/var/cache/apt/archives/*.deb \
		/var/cache/apt/*cache.bin

COPY ./hugo/install.sh /tmp/hugo-install.sh
RUN /bin/sh /tmp/hugo-install.sh && rm -f /tmp/hugo-install.sh

ARG DEVEL_USER=jrms

ENV DEVEL_USER=${DEVEL_USER}

RUN install -v -m 0750 -o ${DEVEL_USER} -g ${DEVEL_USER} -d /opt/jrmsgit
RUN install -v -m 0750 -o ${DEVEL_USER} -g ${DEVEL_USER} -d /opt/jrmsgit/site

USER ${DEVEL_USER}:${DEVEL_USER}
WORKDIR /home/${DEVEL_USER}

ENV USER=${DEVEL_USER}
ENV HOME=/home/${DEVEL_USER}

RUN npm version
RUN npx --version
RUN hugo version

ENV HUGO_BASEURL=http://localhost:8045
ENV HUGO_ENVIRONMENT=development

RUN /usr/local/bin/claude --version

ENTRYPOINT ["/usr/local/bin/user-login.sh"]
