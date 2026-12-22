FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY atendimento ./atendimento
RUN pip install --no-cache-dir ".[painel]" && useradd --create-home app
COPY dados ./dados
COPY avaliacao ./avaliacao
COPY painel ./painel
COPY .streamlit ./.streamlit
ENV PASTA_DADOS=/app/dados
USER app
EXPOSE 8000 8501
CMD ["uvicorn", "atendimento.api:app", "--host", "0.0.0.0", "--port", "8000"]
