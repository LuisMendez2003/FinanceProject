FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# requirements.txt está en UTF-16 (pip freeze desde PowerShell); se convierte a UTF-8.
COPY requirements.txt requirements.utf16.txt
RUN python -c "import pathlib; t=pathlib.Path('requirements.utf16.txt').read_bytes().decode('utf-16'); pathlib.Path('requirements.txt').write_text(t.replace('\r',''), encoding='utf-8')" \
    && grep -v -i -E '^(pytest|iniconfig|pluggy|colorama|watchfiles)==' requirements.txt > requirements.prod.txt \
    && pip install -r requirements.prod.txt \
    && rm requirements.utf16.txt

COPY alembic.ini ./
COPY alembic alembic
COPY app app

RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
