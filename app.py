import os

import requests
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__, static_folder=None)
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")


@app.get("/")
def index():
    return send_from_directory(".", "main.html")


@app.get("/style.css")
def stylesheet():
    return send_from_directory(".", "style.css")


@app.get("/script.js")
def javascript():
    return send_from_directory(".", "script.js")


@app.post("/chat")
def chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    history = data.get("history", [])
    if not message:
        return jsonify({"error": "Введите сообщение."}), 400

    messages = []
    if isinstance(history, list):
        for item in history[-20:]:
            if isinstance(item, dict) and item.get("role") in ("user", "assistant") and isinstance(item.get("content"), str):
                messages.append({"role": item["role"], "content": item["content"]})
    messages.append({"role": "user", "content": message})

    try:
        response = requests.post(
            OLLAMA_URL,
            json={"model": OLLAMA_MODEL, "messages": messages, "stream": False},
            timeout=180,
        )
        response.raise_for_status()
        answer = response.json().get("message", {}).get("content", "").strip()
        if not answer:
            return jsonify({"error": "Модель вернула пустой ответ."}), 502
        return jsonify({"reply": answer})
    except requests.RequestException as exc:
        return jsonify({
            "error": "Не удалось подключиться к Ollama. Проверьте, что Ollama запущена и модель загружена.",
            "details": str(exc),
        }), 502


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
