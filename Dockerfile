FROM python:3.12-alpine3.24 AS base
RUN apk upgrade --no-cache && apk add --no-cache libstdc++ libgcc libgomp

FROM base AS build
RUN apk add --no-cache --virtual .build-deps build-base
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY pyproject.toml requirements.lock ./
RUN python -c "import tomllib; print('\n'.join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))" > /tmp/requirements.txt \
    && pip install --no-cache-dir -c requirements.lock -r /tmp/requirements.txt
COPY src/ src/
COPY data/make_dataset.py data/make_dataset.py
RUN pip install --no-cache-dir --no-deps . \
    && python data/make_dataset.py \
    && python -m nids.train

FROM base AS runtime
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MODEL_DIR=/app/artifacts
WORKDIR /app
RUN addgroup -S nids && adduser -S -G nids -h /app nids
COPY --from=build /opt/venv /opt/venv
COPY --from=build --chown=nids:nids /app/artifacts /app/artifacts
COPY --chown=nids:nids migrations /app/migrations
USER nids
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
    CMD python -c "import json,urllib.request; assert json.load(urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=2))['model_loaded']"
CMD ["uvicorn", "nids.api:app", "--host", "0.0.0.0", "--port", "8000"]
