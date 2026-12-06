# import sounddevice as sd
# import vosk
# import json

# #загрузка модели
# model = vosk.Model("model")

# recognizer = vosk.KaldiRecognizer(model,16000)

# sample_rate = 16000

# print("Говорите в микрофон...")

# try:
#     with sd.RawInputStream(samplerate=16000, blocksize=8000,dtype="int16",channels=1) as stream:
#         while True:
#             data , overflowed=stream.read(4000)

#             if recognizer.AcceptWaveform(bytes(data)):
#                 result = json.loads(recognizer.Result())
#                 text = result["text"]

#                 if text:
#                     print("Вы сказали: ",text)
# except KeyboardInterrupt:
#     print("Распознование остановлено")
import re
from collections import deque
import numpy as np
import sounddevice as sd
import torch
import whisper

# Настройки записи и определения тишины
SAMPLE_RATE = 16000
BLOCK_DURATION = 0.2
PRE_BUFFER_SECONDS = 0.6
SILENCE_DURATION = 1.2
NOISE_MULTIPLIER = 2.5

# Короткий промпт без запятых, чтобы Whisper не спамил пунктуацией
NUMBER_PROMPT = "1 2 3 4 5 10 100 1/2 3/4 3.5"

print("Загрузка модели Whisper Turbo...")
device = "cuda" if torch.cuda.is_available() else "cpu"
model = whisper.load_model("turbo", device=device)

block_size = int(SAMPLE_RATE * BLOCK_DURATION)
silence_blocks_limit = int(SILENCE_DURATION / BLOCK_DURATION)
pre_buffer_limit = int(PRE_BUFFER_SECONDS / BLOCK_DURATION)

# Словари для программного перевода слов в числа и дроби
NUMERATORS = {
    "ноль": "0", "нуль": "0",
    "одна": "1", "один": "1", "одну": "1", "одной": "1",
    "две": "2", "два": "2", "двух": "2", "двумя": "2",
    "три": "3", "трех": "3", "трёх": "3",
    "четыре": "4", "четырех": "4", "четырёх": "4",
    "пять": "5", "пяти": "5",
    "шесть": "6", "шести": "6",
    "семь": "7", "семи": "7",
    "восемь": "8", "восьми": "8",
    "девять": "9", "девяти": "9",
    "десять": "10", "десяти": "10",
    "одиннадцать": "11", "двенадцать": "12", "пятнадцать": "15", "двадцать": "20"
}

DENOMINATORS = {
    "вторых": "2", "вторая": "2", "вторую": "2", "второй": "2",
    "третьих": "3", "третья": "3", "третью": "3", "третьей": "3",
    "четвертых": "4", "четвёртых": "4", "четвертая": "4", "четвёртая": "4", "четвертую": "4", "четвёртую": "4",
    "пятых": "5", "пятая": "5", "пятую": "5", "пятой": "5",
    "шестых": "6", "шестая": "6", "шестую": "6", "шестой": "6",
    "седьмых": "7", "седьмая": "7", "седьмую": "7", "седьмой": "7",
    "восьмых": "8", "восьмая": "8", "восьмую": "8", "восьмой": "8",
    "девятых": "9", "девятая": "9", "девятую": "9", "девятой": "9",
    "десятых": "10", "десятая": "10", "десятую": "10", "десятой": "10",
    "сотых": "100", "сотая": "100", "сотую": "100", "сотой": "100",
    "тысячных": "1000", "тысячная": "1000", "тысячную": "1000", "тысячной": "1000"
}

def format_transcription(text: str) -> str:
    """Гарантированно переводит русские дроби в цифры и убирает лишние запятые."""
    # 1. Убираем пробелы внутри чисел ("1 500" -> "1500")
    text = re.sub(r'(?<=\d)\s+(?=\d)', '', text)

    # 2. Обработка десятичных дробей вида "3 целых 5 десятых" или "три целых пять десятых"
    def replace_decimal(match):
        whole_raw = match.group(1).lower()
        frac_raw = match.group(2).lower()
        denom_raw = match.group(3).lower()

        whole = NUMERATORS.get(whole_raw, whole_raw)
        frac = NUMERATORS.get(frac_raw, frac_raw)

        if "сот" in denom_raw and len(frac) == 1:
            frac = "0" + frac
        elif "тысяч" in denom_raw:
            frac = frac.zfill(3)

        return f"{whole}.{frac}"

    num_pattern = r'(\d+|' + '|'.join(NUMERATORS.keys()) + r')'
    denom_pattern = r'(' + '|'.join(DENOMINATORS.keys()) + r')'

    text = re.sub(
        rf'\b{num_pattern}\s+цел(?:ых|ая|ую|ой)?\s+{num_pattern}\s+{denom_pattern}\b',
        replace_decimal,
        text,
        flags=re.IGNORECASE
    )

    # 3. Обработка обыкновенных дробей вида "одна вторая", "3 четвертых", "семь восьмых"
    def replace_fraction(match):
        num_raw = match.group(1).lower()
        denom_raw = match.group(2).lower()
        num = NUMERATORS.get(num_raw, num_raw)
        denom = DENOMINATORS.get(denom_raw, denom_raw)
        return f"{num}/{denom}"

    text = re.sub(
        rf'\b{num_pattern}\s+{denom_pattern}\b',
        replace_fraction,
        text,
        flags=re.IGNORECASE
    )

    # 4. Популярные разговорные дроби ("полтора", "с половиной", "четверть")
    text = re.sub(r'\b(\d+)\s+с\s+половиной\b', r'\1.5', text, flags=re.IGNORECASE)
    text = re.sub(r'\bполтора\b|\bполторы\b', '1.5', text, flags=re.IGNORECASE)
    text = re.sub(r'\bчетверть\b', '1/4', text, flags=re.IGNORECASE)

    # 5. Заменяем запятую между цифрами на точку ("3,5" -> "3.5")
    text = re.sub(r'(?<=\d),(?=\d)', '.', text)

    # 6. Очистка лишних запятых (если Whisper поставил их в короткой фразе без союзов)
    text = re.sub(r',\s*,+', ',', text)
    text = re.sub(r',\s*([.!?])', r'\1', text)
    text = re.sub(r',\s*$', '', text)
    # Если во фразе меньше 4 слов, убираем запятые (обычно там они ошибочны)
    if len(text.split()) <= 4:
        text = text.replace(',', '')

    return text.strip()

def calibrate_noise(stream, duration=1.5):
    print(f"🤫 Помолчите {duration} сек. Идет настройка под ваш микрофон...")
    volumes = []
    for _ in range(int(duration / BLOCK_DURATION)):
        data, _ = stream.read(block_size)
        volumes.append(np.sqrt(np.mean(data.flatten() ** 2)))
    
    ambient_noise = np.mean(volumes)
    threshold = max(ambient_noise * NOISE_MULTIPLIER, 0.008)
    print(f"🎚️ Уровень шума: {ambient_noise:.4f} -> Порог срабатывания: {threshold:.4f}")
    return threshold

audio_buffer = []
pre_buffer = deque(maxlen=pre_buffer_limit)
silence_blocks = 0
is_speaking = False

with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32") as stream:
    silence_threshold = calibrate_noise(stream)
    print("✅ Готово! Говорите в микрофон (скажите 'стоп' для выхода).\n")

    while True:
        data, overflowed = stream.read(block_size)
        audio_chunk = data.flatten()
        volume = np.sqrt(np.mean(audio_chunk ** 2))

        if volume > silence_threshold:
            if not is_speaking:
                print("🎙️ Слушаю...")
                is_speaking = True
                audio_buffer.extend(pre_buffer)
                pre_buffer.clear()

            audio_buffer.append(audio_chunk)
            silence_blocks = 0

        elif is_speaking:
            audio_buffer.append(audio_chunk)
            silence_blocks += 1

            if silence_blocks >= silence_blocks_limit:
                print("⏳ Распознаю...")
                full_audio = np.concatenate(audio_buffer)

                max_val = np.max(np.abs(full_audio))
                if max_val > 0:
                    full_audio = full_audio / max_val * 0.9

                result = model.transcribe(
                    full_audio,
                    language="ru",
                    fp16=(device == "cuda"),
                    condition_on_previous_text=False,
                    initial_prompt=NUMBER_PROMPT
                )
                raw_text = result["text"].strip()
                text = format_transcription(raw_text)

                if text:
                    print(f"🗣️ Вы сказали: {text}\n")

                    clean_text = text.lower().strip(".,!? ")
                    if clean_text == "стоп":
                        print("🛑 Команда 'стоп' распознана. Завершение работы.")
                        break

                audio_buffer = []
                silence_blocks = 0
                is_speaking = False
        else:
            pre_buffer.append(audio_chunk)