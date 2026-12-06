from flask import Flask, render_template, request, jsonify
import requests

app = Flask(__name__)

URL = "http://127.0.0.1:11434/api/chat"
MODEL_NAME = "qwen3.5:4b"

@app.route("/")
@app.route("/index")
def main():
    return render_template('main.html')

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()

    if not data or "text" not in data:
        return jsonify({
            "error": "Сообщение обязательно"}),400
    user_text = data["text"]
    payload = {
            "model": MODEL_NAME,
            "messages": [
                {
                    "role": "system",
                    "content": "Ты психологический помощник. Тебе нужно максимально помочь человеку в его проблемах в жизни."
                },
                {
                    "role": "user",
                    "content": user_text
                }
            ],
            "stream": False, # сразу весь ответ
            "keep_alive": "10m", # хранится в памяти 10 минут
            "think": False,

            "options": {
                "temperature": 0.6 
            }
        }
    response = requests.post(URL,json=payload,timeout=240)
    response.raise_for_status()

    result = response.json()

    return jsonify({"response" : result["message"]["content"]})



app.run()