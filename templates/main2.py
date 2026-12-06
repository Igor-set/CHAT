import requests
url = "http://127.0.0.1:11434/api/chat"

data = {
    "model":"llama3.2",
    "messages" : [
        {
            "role": "user",
            "content" : "Объясни что такое Fastpi"
        }
    ],
    "stream" : False
}

response = requests.post(url , json = data)

result = response.json()

print(result)