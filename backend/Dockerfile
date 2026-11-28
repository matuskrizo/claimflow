# --- build stage: install dependencies into a virtualenv -----------------------------------
FROM python:3.13-slim AS build
WORKDIR /app
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
COPY pyproject.toml ./
COPY claimflow ./claimflow
RUN pip install --no-cache-dir .

# --- runtime stage: small image, non-root user ---------------------------------------------
FROM python:3.13-slim
ENV PATH="/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    CLAIMFLOW_DATABASE_PATH=/data/claimflow.db \
    CLAIMFLOW_EVALS_DIR=/app/evals \
    CLAIMFLOW_POLICIES_DIR=/app/policies
RUN useradd --create-home --uid 10001 app && mkdir /data && chown app /data
COPY --from=build /venv /venv
# Eval results as of build time, shown on the "O aplikácii" page.
COPY evals/reports /app/evals/reports
# Register of fictional policies, opened from the claim detail.
COPY policies /app/policies
USER app
WORKDIR /home/app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"
CMD ["uvicorn", "claimflow.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
