FROM python:3.12-slim

WORKDIR /srv

COPY requirements.txt .
# torch из CPU-индекса: GPU в контейнере нет, CUDA-сборка не нужна и весит несколько ГБ
RUN pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["sh", "entrypoint.sh"]
