FROM jupyterhub/jupyterhub:5.5.5

WORKDIR /srv/rfic

COPY pyproject.toml README.md LICENSE NOTICE /srv/rfic/
COPY src /srv/rfic/src

RUN python3 -m pip install --no-cache-dir "/srv/rfic[jupyterhub]"

COPY labs/keycloak-jupyterhub/jupyterhub/jupyterhub_config.py /srv/jupyterhub/jupyterhub_config.py

WORKDIR /srv/jupyterhub

