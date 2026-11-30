FROM rust:1-bookworm AS builder

RUN apt-get update && apt-get install -y git

WORKDIR /build

RUN git clone https://github.com/rojo-rbx/rbx-dom.git

WORKDIR /build/rbx-dom

RUN cargo install --path rbx_util --root /out

FROM python:3.11-slim-bookworm

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY --from=builder /out/bin/rbx-util /usr/local/bin/rbx-util

EXPOSE 8000

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
