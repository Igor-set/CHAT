const GIGAAM_WS_URL = "ws://127.0.0.1:8013/ws/asr/ctc";
const form = document.getElementById("chat-form");
const input = document.getElementById("message-input");
const messagesEl = document.getElementById("messages");
const welcomeEl = document.getElementById("welcome");
const sendBtn = document.getElementById("send-btn");
const micBtn = document.getElementById("mic-btn");
const voiceStatus = document.getElementById("voice-status");
const voiceStatusText = document.getElementById("voice-status-text");

let history = [];
let socket = null;
let audioContext = null;
let mediaStream = null;
let processor = null;
let sourceNode = null;
let muteNode = null;
let isRecording = false;
let voiceFinal = "";
let flushTimer = null;
let sendInProgress = false;

function setVoiceStatus(text, visible = true) {
  voiceStatusText.textContent = text;
  voiceStatus.classList.toggle("visible", visible);
}

function addMessage(role, text, isError = false) {
  welcomeEl.hidden = true;
  const row = document.createElement("article");
  row.className = "message " + role + (isError ? " error" : "");
  const avatar = document.createElement("div");
  avatar.className = "avatar";
  avatar.textContent = role === "user" ? "В" : "AI";
  const content = document.createElement("div");
  content.className = "message-content";
  const name = document.createElement("div");
  name.className = "message-name";
  name.textContent = role === "user" ? "Вы" : "CHAT";
  const body = document.createElement("div");
  body.className = "message-text";
  body.textContent = text;
  content.append(name, body);
  row.append(avatar, content);
  messagesEl.appendChild(row);
  row.scrollIntoView({ behavior: "smooth", block: "end" });
  return body;
}

function resizeInput() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 160) + "px";
}

async function sendMessage(text) {
  const message = (text ?? input.value).trim();
  if (!message || sendInProgress) return;
  sendInProgress = true;
  input.value = "";
  resizeInput();
  addMessage("user", message);
  const previousHistory = history.slice();
  history.push({ role: "user", content: message });
  sendBtn.disabled = true;
  const pending = addMessage("assistant", "Думаю…");
  try {
    const response = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, history: previousHistory })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Ошибка сервера");
    pending.textContent = data.reply;
    history.push({ role: "assistant", content: data.reply });
  } catch (error) {
    pending.textContent = error.message || "Не удалось отправить сообщение.";
    pending.parentElement.parentElement.classList.add("error");
    history.pop();
  } finally {
    sendInProgress = false;
    sendBtn.disabled = false;
    messagesEl.lastElementChild?.scrollIntoView({ behavior: "smooth", block: "end" });
  }
}

form.addEventListener("submit", event => { event.preventDefault(); sendMessage(); });
input.addEventListener("input", resizeInput);
input.addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); form.requestSubmit(); }
});
document.querySelectorAll(".suggestion").forEach(button => button.addEventListener("click", () => {
  input.value = button.dataset.prompt || "";
  resizeInput();
  input.focus();
}));
document.getElementById("new-chat").addEventListener("click", clearChat);
document.getElementById("clear-chat").addEventListener("click", clearChat);

function clearChat() {
  history = [];
  messagesEl.replaceChildren();
  welcomeEl.hidden = false;
  input.value = "";
  resizeInput();
  input.focus();
}

function toPCM16(samples) {
  const output = new Int16Array(samples.length);
  for (let i = 0; i < samples.length; i++) {
    const sample = Math.max(-1, Math.min(1, samples[i]));
    output[i] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
  }
  return output;
}

function downsample(samples, inputRate) {
  if (inputRate === 16000) return toPCM16(samples);
  const ratio = inputRate / 16000;
  const length = Math.floor(samples.length / ratio);
  const output = new Float32Array(length);
  for (let i = 0; i < length; i++) {
    const start = Math.floor(i * ratio);
    const end = Math.min(Math.floor((i + 1) * ratio), samples.length);
    let sum = 0;
    for (let j = start; j < end; j++) sum += samples[j];
    output[i] = sum / Math.max(1, end - start);
  }
  return toPCM16(output);
}

async function startRecording() {
  if (!navigator.mediaDevices?.getUserMedia) {
    addMessage("assistant", "Микрофон доступен только в защищённом контексте: localhost или HTTPS.", true);
    return;
  }
  try {
    setVoiceStatus("Подключаюсь к GigaAM…");
    socket = new WebSocket(GIGAAM_WS_URL);
    socket.binaryType = "arraybuffer";
    await new Promise((resolve, reject) => {
      const timeout = setTimeout(() => reject(new Error("GigaAM не ответил за 8 секунд.")), 8000);
      socket.addEventListener("open", () => { clearTimeout(timeout); resolve(); }, { once: true });
      socket.addEventListener("error", () => { clearTimeout(timeout); reject(new Error("Нет соединения с GigaAM. Проверьте сервер на порту 8013.")); }, { once: true });
    });
    socket.onmessage = handleAsrMessage;
    socket.onclose = () => {
      if (isRecording) stopRecording(false);
    };

    mediaStream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true }
    });
    audioContext = new (window.AudioContext || window.webkitAudioContext)();
    if (audioContext.state === "suspended") await audioContext.resume();
    sourceNode = audioContext.createMediaStreamSource(mediaStream);
    processor = audioContext.createScriptProcessor(4096, 1, 1);
    muteNode = audioContext.createGain();
    muteNode.gain.value = 0;
    processor.onaudioprocess = event => {
      if (!isRecording || !socket || socket.readyState !== WebSocket.OPEN) return;
      const pcm = downsample(event.inputBuffer.getChannelData(0), audioContext.sampleRate);
      if (pcm.length) socket.send(pcm.buffer);
    };
    sourceNode.connect(processor);
    processor.connect(muteNode);
    muteNode.connect(audioContext.destination);
    isRecording = true;
    voiceFinal = "";
    micBtn.classList.add("recording");
    micBtn.setAttribute("aria-label", "Остановить запись");
    setVoiceStatus("Слушаю… говорите");
  } catch (error) {
    cleanupAudio();
    if (socket && socket.readyState < WebSocket.CLOSING) socket.close();
    socket = null;
    setVoiceStatus("", false);
    addMessage("assistant", error.message || "Не удалось включить микрофон.", true);
  }
}

function handleAsrMessage(event) {
  let data;
  try { data = JSON.parse(event.data); } catch { return; }
  if (data.type === "ready") { setVoiceStatus("Слушаю… говорите"); return; }
  if (data.type === "partial") {
    const text = (data.text || data.raw || "").trim();
    if (text) {
      input.value = text;
      resizeInput();
      setVoiceStatus("Распознаю речь…");
    }
    return;
  }
  if (data.type === "final") {
    const text = (data.text || data.raw || "").trim();
    if (!text) return;
    voiceFinal = voiceFinal ? voiceFinal + " " + text : text;
    input.value = voiceFinal;
    resizeInput();
    setVoiceStatus("Фраза распознана");
    clearTimeout(flushTimer);
    flushTimer = setTimeout(() => {
      if (voiceFinal.trim()) {
        const phrase = voiceFinal.trim();
        voiceFinal = "";
        sendMessage(phrase);
      }
    }, 900);
  }
}

function cleanupAudio() {
  if (processor) { processor.disconnect(); processor.onaudioprocess = null; processor = null; }
  if (sourceNode) { sourceNode.disconnect(); sourceNode = null; }
  if (muteNode) { muteNode.disconnect(); muteNode = null; }
  if (mediaStream) { mediaStream.getTracks().forEach(track => track.stop()); mediaStream = null; }
  if (audioContext) { audioContext.close().catch(() => {}); audioContext = null; }
}

function stopRecording(closeSocket = true) {
  if (!isRecording && !socket) return;
  isRecording = false;
  micBtn.classList.remove("recording");
  micBtn.setAttribute("aria-label", "Начать голосовой ввод");
  cleanupAudio();
  if (socket && socket.readyState === WebSocket.OPEN) {
    socket.send("flush");
    if (closeSocket) {
      clearTimeout(flushTimer);
      flushTimer = setTimeout(() => {
        if (voiceFinal.trim()) {
          const phrase = voiceFinal.trim();
          voiceFinal = "";
          sendMessage(phrase);
        }
        if (socket && socket.readyState < WebSocket.CLOSING) socket.close();
        socket = null;
        setVoiceStatus("", false);
      }, 1200);
    }
  } else {
    setVoiceStatus("", false);
  }
}

micBtn.addEventListener("click", () => isRecording ? stopRecording() : startRecording());
window.addEventListener("beforeunload", () => {
  if (socket && socket.readyState < WebSocket.CLOSING) socket.close();
  cleanupAudio();
});
