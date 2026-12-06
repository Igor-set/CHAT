# CHAT — локальный ИИ-чат с голосовым вводом

CHAT — веб-интерфейс для общения с локальной моделью через Ollama. Голосовой ввод работает через [GigaAM Flow Server](https://github.com/aidarhk/gigaam-flow-server).

## Возможности
- Текстовый чат с локальной моделью Ollama.
- Потоковое распознавание речи через GigaAM Flow Server.
- PCM16LE mono 16 kHz по WebSocket.
- Промежуточный текст распознавания и отправка финальной фразы.
- Адаптивный тёмный интерфейс.

## Запуск
1. Установите зависимости: `pip install -r requirements.txt`.
2. Запустите Ollama и загрузите модель, например `ollama pull llama3.2`.
3. Запустите GigaAM Flow Server по инструкции его репозитория. По умолчанию используется `ws://127.0.0.1:8013/ws/asr/ctc`.
4. Запустите приложение: `python app.py`.
5. Откройте `http://127.0.0.1:5000`.

Модель можно изменить переменной окружения `OLLAMA_MODEL` (по умолчанию `llama3.2`). Адрес Ollama API: `http://127.0.0.1:11434/api/chat`.

## Файлы
- `app.py` — Flask API для общения с Ollama.
- `main.html` — интерфейс.
- `style.css` — стили.
- `script.js` — логика чата и аудиопоток GigaAM.
- `requirements.txt` — Python-зависимости.
