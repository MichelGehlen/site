FROM python:3.12-slim

WORKDIR /app

COPY app.py README.md requirements.txt index.html ./

ENV PORT=8000
EXPOSE 8000

CMD ["python", "app.py"]
