# Omni-Agent: web UI by default; any other command works too, e.g.
#   docker run --rm -v "$PWD:/data" ghcr.io/omni-verses/omni-agent open /data/recording.wav
#   docker run --rm -e OPENAI_API_KEY -v "$PWD:/data" ghcr.io/omni-verses/omni-agent run "question" -i /data/file
# The perception experts (torch + models) are in the larger image built from Dockerfile.full.

FROM python:3.11-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY omni_agent ./omni_agent
# wheels for the package and every dependency, so the runtime image needs no compiler (arm64 included)
RUN pip wheel --wheel-dir /wheels ".[perception,mcp]"

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg tesseract-ocr file \
 && rm -rf /var/lib/apt/lists/*
COPY --from=build /wheels /tmp/wheels
RUN pip install --no-index --find-links /tmp/wheels "omni-agent-harness[perception,mcp]" \
 && rm -rf /tmp/wheels
RUN useradd --create-home --uid 1000 omni \
 && mkdir -p /data \
 && chown omni:omni /data
USER omni
ENV OMNI_AGENT_CACHE=/home/omni/.cache/omni-agent \
    MPLCONFIGDIR=/home/omni/.cache/matplotlib
WORKDIR /data
EXPOSE 3080
ENTRYPOINT ["omni-agent"]
# Binds all interfaces inside the container; without OMNI_AGENT_WEB_TOKEN a token is generated and printed.
CMD ["web", "--host", "0.0.0.0", "--port", "3080", "--no-open", "--runs-dir", "/data/runs"]
