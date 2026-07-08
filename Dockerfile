# MSME Financial Health Card - API image for Render (Docker runtime)
#
# Builds a self-contained image: installs backend deps, then regenerates the
# synthetic dataset and scored output at build time (the generator is seeded,
# so the data is identical every build) rather than relying on committed
# data files.
#
# Render sets $PORT automatically at runtime; it defaults to 8000 for local
# `docker run` without -e PORT=....

FROM python:3.11-slim

WORKDIR /app

COPY api/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY data_generator/ ./data_generator/
COPY scoring_engine/ ./scoring_engine/
COPY api/ ./api/

RUN python data_generator/generate_synthetic_data.py \
    && python scoring_engine/health_card_scorer.py

ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT}"]
