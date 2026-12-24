# A imagem leva só o Python e as bibliotecas: nenhuma chave fica gravada nela.
# O código e as configurações vêm da pasta do projeto, pelo docker-compose.yml.
FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

CMD ["python", "polling/listener.py"]
