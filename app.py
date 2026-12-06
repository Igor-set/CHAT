# from flask import Flask, render_template, request, jsonify
# import requests

# app = Flask(__name__)

# URL = "http://127.0.0.1:11434/api/chat"
# MODEL_NAME = "qwen3.5:4b"

# @app.route("/")
# @app.route("/index")
# def main():
#     return render_template('main.html')
# def load_history():
#     if not HISTORY.exits():
#         return {}
#     try
# @app.route("/chat", methods=["POST"])
# def chat():
#     data = request.get_json()

#     if not data or "text" not in data:
#         return jsonify({
#             "error": "Сообщение обязательно"}),400
#     user_text = data["text"]
#     payload = {
#             "model": MODEL_NAME,
#             "messages": [
#                 {
#                     "role": "system",
#                     "content": "Ты психологический помощник. Тебе нужно максимально помочь человеку в его проблемах в жизни."
#                 },
#                 {
#                     "role": "user",
#                     "content": user_text
#                 }
#             ],
#             "stream": False, # сразу весь ответ
#             "keep_alive": "10m", # хранится в памяти 10 минут
#             "think": False,

#             "options": {
#                 "temperature": 0.6 
#             }
#         }
#     response = requests.post(URL,json=payload,timeout=240)
#     response.raise_for_status()

#     result = response.json()

#     return jsonify({"response" : result["message"]["content"]})



# app.run()
import json
from pathlib import Path
from flask import Flask, render_template, request, jsonify
import requests

app = Flask(__name__)

# Стандартный эндпоинт чата Ollama (поправьте порт, если у вас другой)
URL = URL = "http://127.0.0.1:11434/api/chat"
MODEL_NAME = "qwen3.5:4b"
HISTORY_FILE = Path("history.json")
SYSTEM_PROMPT = "Ты психологический помощник. Тебе нужно максимально помочь человеку в его проблемах в жизни."


def load_history() -> dict[str, list[dict[str, str]]]:
    if not HISTORY_FILE.exists():
        return {}
    try:
        with HISTORY_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_history(history: dict[str, list[dict[str, str]]]) -> None:
    tmp_file = HISTORY_FILE.with_suffix(".tmp")
    with tmp_file.open("w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)
    tmp_file.replace(HISTORY_FILE)


def get_user_messages(user_id: str | int) -> list[dict[str, str]]:
    history = load_history()
    messages = history.get(str(user_id), [])
    return [
        msg for msg in messages
        if isinstance(msg, dict) and "role" in msg and "content" in msg
    ]


def append_message(user_id: str | int, role: str, content: str) -> None:
    history = load_history()
    uid = str(user_id)
    user_msgs = get_user_messages(uid)
    user_msgs.append({"role": role, "content": content})
    history[uid] = user_msgs
    save_history(history)


@app.route("/")
@app.route("/index")
def main():
    return render_template("main.html")


@app.route("/history/<user_id>", methods=["GET"])
def history_route(user_id: str):
    """Возвращает сохраненную историю для отрисовки при открытии страницы."""
    return jsonify({"messages": get_user_messages(user_id)})


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()

    if not data or not data.get("text", "").strip():
        return jsonify({"error": "Сообщение обязательно"}), 400

    user_text = data["text"].strip()
    user_id = str(data.get("user_id", "default_user"))

    # Собираем контекст: system -> история из history.json -> новое сообщение
    past_messages = get_user_messages(user_id)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(past_messages)
    messages.append({"role": "user", "content": user_text})

    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": False,
        "keep_alive": "10m",
        "think": False,
        "options": {
            "temperature": 0.6
        }
    }

    try:
        response = requests.post(URL, json=payload, timeout=240)
        response.raise_for_status()
        result = response.json()
        assistant_text = result["message"]["content"]
    except Exception as e:
        return jsonify({"error": f"Ошибка обращения к модели: {str(e)}"}), 500

    # Сохраняем вопрос пользователя и ответ модели в history.json
    append_message(user_id, "user", user_text)
    append_message(user_id, "assistant", assistant_text)

    return jsonify({"response": assistant_text})


if __name__ == "__main__":
    app.run(debug=True)