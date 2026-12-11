"""Which Ollama model every tool uses.

Local runs (python3 main.py, or the server on your laptop) use llama3.2 on your own Ollama.
The online deploy sets these in its settings instead (see .env.example):
    OLLAMA_HOST=https://ollama.com    use Ollama Cloud instead of your own Ollama
    OLLAMA_API_KEY=...                the key from ollama.com
    OLLAMA_MODEL=gemma4:31b           a model that Ollama Cloud has
The ollama package reads OLLAMA_HOST and OLLAMA_API_KEY by itself.
"""
import os

MODEL = os.environ.get("OLLAMA_MODEL", "") or "llama3.2"
