# import gigaam
# import sounddevice as sd
# import numpy as np

# import wave
# import tempfile
# import os
# import time
# import threading

# from collections import deque
# from transformers import AutoModel

# SAMPLE_RATE = 16000
# BLOCK_SIZE = 1600
# WINDOW_SECONDS = 16
# UPDATE_INTERVAL = 3
# MODEL_NAME = "rnnt"

# print("download GigaAm")

# model = AutoModel.from_pretrained(
#     "ai-sage/GigaAM-v3",
#     revision="e2e_rnnt",
#     trust_remote_code=True
# )

# print("Model has alredy downloaded ")

# audio_buffer = deque(maxlen=200)
# buffer_lock = threading.Lock()
# stop_event = threading.Event()

# def audio_callback(indata , frames,time_info,status):
#     if status : 
#         print("Audio_status:", status)
#     audio = indata[:,0].copy()

#     with buffer_lock:
#         audio_buffer.append(audio)

# def save_wav(audio):
#     pcm16 = (np.clip(audio, -1.0 , 1.0)*32767).astype("<12")

#     fd , path = tempfile.mkstemp(suffiz=".wav")

#     os.close(fd)

#     with wave.open(path , "wb" ) as wav:
#         wav.setnchannels(1)
#         wav.setsampwidth(2)
#         wav.setframerate(SAMPLE_RATE)
#         wav.writeframes(pcm16.tobytes())

#     return path

# def recognize(audio):
#     path=save_wav(audio)

#     try:
#         result = model.trancribe(path)

#         if isinstance(result , str):
#             return result.strip()
#         return str(result)
#     finally:
#         if os.path.exists(path):
#             os.remove(path)


# def main():
#     print("\n Слушаю микрофон... ")
#     print("для остановки нажмите ctrl + c")

#     last_text=""
#     try:
#         with sd.InputStream(
#             samplerate=SAMPLE_RATE,
#             channels=1,
#             dtype="float32",
#             blocksize=BLOCK_SIZE,
#             callback=audio_callback
#         ):
            
#             while not stop_event.is_set():
#                 time.sleep(UPDATE_INTERVAL)
#                 with buffer_lock:
#                     if not audio_buffer:
#                         continue
#                     chunks = list(audio_buffer)
#                 audio = np.concatenate(audio)

#                 max_samples = SAMPLE_RATE * WINDOW_SECONDS

#                 audio = audio[-max_samples:]

#                 if len(audio) < SAMPLE_RATE*2:
#                     continue
#                 print("распознаю")

#                 try:
#                     text = recognize(audio)

#                     if text and text!=last_text:
#                         print(f"Текст : {text}")
#                         last_text=text
#                 except:
#                     print("ошибка распознавания")
#     except KeyboardInterrupt:
#         print("Остановка")
#     finally:
#         stop_event.set()

# main()

import json
import os
import time
import wave
import tempfile
import threading
from pathlib import Path
from collections import deque

import numpy as np
import sounddevice as sd
from transformers import AutoConfig, AutoModel


# =====================================================
# НАСТРОЙКИ
# =====================================================

SAMPLE_RATE = 16000
BLOCK_SIZE = 1600

WINDOW_SECONDS = 16
UPDATE_INTERVAL = 3

MODEL_PATH = Path(r"D:\proekts\model\GigaAM-v3")


# =====================================================
# ПРОВЕРКА ФАЙЛОВ МОДЕЛИ
# =====================================================

print("[INFO] Проверяю файлы модели...")

required_files = [
    "config.json",
    "modeling_gigaam.py",
    "pytorch_model.bin",
    "tokenizer.model",
]

if not MODEL_PATH.is_dir():
    raise FileNotFoundError(
        f"Папка модели не найдена: {MODEL_PATH}"
    )

for filename in required_files:
    file_path = MODEL_PATH / filename

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Не найден файл модели: {file_path}"
        )

    print(f"[OK] {filename}")


# Проверяем корректность config.json
config_path = MODEL_PATH / "config.json"

with open(config_path, "r", encoding="utf-8") as f:
    json.load(f)

print("[INFO] config.json корректный")


# =====================================================
# ЗАГРУЗКА КОНФИГУРАЦИИ
# =====================================================

print("[INFO] Загружаю конфигурацию...")

config = AutoConfig.from_pretrained(
    str(MODEL_PATH),
    trust_remote_code=True,
    local_files_only=True
)

# Указываем модели локальную папку
config._name_or_path = str(MODEL_PATH)

# Убираем ссылку на ревизию Hugging Face
config._commit_hash = None

# Отключаем отдельный кэш
config.cache_dir = None

print("[INFO] config.name_or_path:", config.name_or_path)
print(
    "[INFO] tokenizer exists:",
    (MODEL_PATH / "tokenizer.model").is_file()
)


# =====================================================
# ЗАГРУЗКА GIGAAM
# =====================================================

print("[INFO] Загружаю GigaAM-v3...")
print("[INFO] Это может занять некоторое время")

model = AutoModel.from_pretrained(
    str(MODEL_PATH),
    config=config,
    trust_remote_code=True,
    local_files_only=True
)

model.eval()

print("[INFO] Модель успешно загружена")


# =====================================================
# АУДИОБУФЕР
# =====================================================

audio_buffer = deque(maxlen=200)

buffer_lock = threading.Lock()
stop_event = threading.Event()


# =====================================================
# CALLBACK МИКРОФОНА
# =====================================================

def audio_callback(indata, frames, time_info, status):
    if status:
        print("[AUDIO STATUS]:", status)

    audio = indata[:, 0].copy()

    with buffer_lock:
        audio_buffer.append(audio)


# =====================================================
# СОХРАНЕНИЕ WAV
# =====================================================

def save_wav(audio):
    pcm16 = (
        np.clip(audio, -1.0, 1.0) * 32767
    ).astype("<i2")

    fd, path = tempfile.mkstemp(suffix=".wav")

    os.close(fd)

    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm16.tobytes())

    return path


# =====================================================
# РАСПОЗНАВАНИЕ
# =====================================================

def recognize(audio):
    path = save_wav(audio)

    try:
        result = model.transcribe(path)

        if isinstance(result, str):
            return result.strip()

        return str(result)

    finally:
        if os.path.exists(path):
            os.remove(path)


# =====================================================
# ОСНОВНОЙ ЦИКЛ
# =====================================================

def main():
    print()
    print("[INFO] Слушаю микрофон...")
    print("[INFO] Для остановки нажмите Ctrl+C")
    print()

    last_text = ""

    try:
        with sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            blocksize=BLOCK_SIZE,
            callback=audio_callback
        ):

            while not stop_event.is_set():
                time.sleep(UPDATE_INTERVAL)

                # Получаем аудиоданные
                with buffer_lock:
                    if not audio_buffer:
                        continue

                    chunks = list(audio_buffer)

                # Объединяем аудиофрагменты
                audio = np.concatenate(
                    chunks,
                    axis=0
                )

                # Оставляем последние 16 секунд
                max_samples = SAMPLE_RATE * WINDOW_SECONDS

                audio = audio[-max_samples:]

                # Нужно минимум 2 секунды аудио
                if len(audio) < SAMPLE_RATE * 2:
                    continue

                print("[INFO] Распознаю...", flush=True)

                try:
                    text = recognize(audio)

                    if text and text != last_text:
                        print("[ТЕКСТ]:", text)

                        last_text = text

                except Exception as e:
                    print(
                        "[ERROR] Ошибка распознавания:",
                        repr(e)
                    )

    except KeyboardInterrupt:
        print("\n[INFO] Остановка записи")

    except Exception as e:
        print("[ERROR] Ошибка микрофона:", repr(e))

    finally:
        stop_event.set()


# =====================================================
# ЗАПУСК
# =====================================================

if __name__ == "__main__":
    main()