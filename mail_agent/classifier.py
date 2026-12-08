import requests
import json
from mail_agent.config import load_config


config = load_config()

LLM_BASE_URL  = config.llm_base_url
LLM_MODEL = config.llm_model

#Appel au LLM
payload = {
    "model": LLM_MODEL,
    "messages": [
    {
      "role": "system",
      "content": "répond toujours en français",
    },
    {
      "role": "user",
      "content": "Who are you in one sentence?",
    }
  ],
  "reasoning_effort": "none"
}

response = requests.post(f"{LLM_BASE_URL}/chat/completions", json=payload, timeout=60)

response.raise_for_status()

reponse_json = response.json()

print(reponse_json['choices'][0]['message']['content'])






