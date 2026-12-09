FROM assistente-rotinas-api:latest
WORKDIR /mcp
COPY --chown=10001:10001 server.py /mcp/server.py
USER 10001
EXPOSE 8080
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
