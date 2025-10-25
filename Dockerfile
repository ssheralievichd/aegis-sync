FROM python:3.11-slim

ENV PYTHONUNBUFFERED 1
ENV PYTHONDONTWRITEBYTECODE 1

WORKDIR /app

COPY pyproject.toml .

RUN pip install --no-cache-dir uv && \
  uv sync --system

COPY . /app
