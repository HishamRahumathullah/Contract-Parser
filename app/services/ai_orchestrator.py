import os
import json
import hashlib
import asyncio
from typing import Dict, List
from datetime import datetime
import groq
import httpx
from diskcache import Cache
import sqlite3
import openai
from app.core.config import settings

# Configuration
GROQ_CLIENT = groq.Client(api_key=settings.GROQ_API_KEY)
OPENROUTER_API_KEY = settings.OPENROUTER_API_KEY
OPENAI_API_KEY = settings.OPENAI_API_KEY
OPENAI_MAX_DAILY_COST = settings.OPENAI_MAX_DAILY_COST

# Cache
cache = Cache(settings.CACHE_PATH)

# Cost tracking
def init_cost_db():
    with sqlite3.connect('/data/cost.db') as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS ai_cost (
                id INTEGER PRIMARY KEY,
                provider TEXT,
                model TEXT,
                input_tokens INTEGER,
                output_tokens INTEGER,
                cost_usd REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS daily_cost (
                date TEXT PRIMARY KEY,
                total_cost REAL DEFAULT 0
            )
        ''')

def get_daily_cost() -> float:
    today = datetime.now().strftime('%Y-%m-%d')
    with sqlite3.connect('/data/cost.db') as conn:
        result = conn.execute('SELECT total_cost FROM daily_cost WHERE date = ?', (today,)).fetchone()
        return result[0] if result else 0.0

def track_cost(provider: str, model: str, input_tokens: int, output_tokens: int, cost: float):
    today = datetime.now().strftime('%Y-%m-%d')
    with sqlite3.connect('/data/cost.db') as conn:
        conn.execute(
            'INSERT INTO ai_cost (provider, model, input_tokens, output_tokens, cost_usd) VALUES (?, ?, ?, ?, ?)',
            (provider, model, input_tokens, output_tokens, cost)
        )
        conn.execute(
            'INSERT INTO daily_cost (date, total_cost) VALUES (?, ?) ON CONFLICT(date) DO UPDATE SET total_cost = total_cost + ?',
            (today, cost, cost)
        )

# Initialize on import
try:
    init_cost_db()
except Exception:
    pass # Might fail if /data directory is not available locally without docker, handle gracefully

class AIOrchestrator:
    def __init__(self):
        self.providers = ['groq', 'openrouter', 'openai', 'ollama']

    async def extract_clauses(self, contract_text: str, clause_types: List[str]) -> Dict:
        file_hash = hashlib.sha256(contract_text.encode()).hexdigest()
        cache_key = f"extraction:{file_hash}:{','.join(sorted(clause_types))}"
        
        if cached := cache.get(cache_key):
            return {**cached, 'cached': True}
            
        result = None
        last_error = None
        
        for provider in self.providers:
            try:
                if provider == 'groq':
                    result = await self._groq_extract(contract_text, clause_types)
                elif provider == 'openrouter':
                    result = await self._openrouter_extract(contract_text, clause_types)
                elif provider == 'openai':
                    result = await self._openai_extract(contract_text, clause_types)
                elif provider == 'ollama':
                    result = await self._ollama_extract(contract_text, clause_types)
                    
                if result and result.get('status') != 'error':
                    cache.set(cache_key, result, expire=86400 * 30)
                    return result
            except Exception as e:
                last_error = str(e)
                continue
                
        return {
            'status': 'error',
            'message': 'All AI providers unavailable',
            'last_error': last_error,
            'retry_after': '5 minutes'
        }

    async def _groq_extract(self, text: str, clause_types: List[str]) -> Dict:
        response = GROQ_CLIENT.chat.completions.create(
            model="llama-3.1-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": f"Extract these clause types from the legal contract: {', '.join(clause_types)}. Return valid JSON with 'clauses' array. Each clause must have: type, text, risk_level (low/medium/high/critical), confidence_score (0.0-1.0)."
                },
                {"role": "user", "content": text[:100000]}
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=4000
        )
        result = json.loads(response.choices[0].message.content)
        track_cost('groq', 'llama-3.1-70b', response.usage.prompt_tokens, response.usage.completion_tokens, 0.0)
        return result

    async def _openrouter_extract(self, text: str, clause_types: List[str]) -> Dict:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                'https://openrouter.ai/api/v1/chat/completions',
                headers={
                    'Authorization': f'Bearer {OPENROUTER_API_KEY}',
                    'HTTP-Referer': 'https://contractparser.app',
                    'X-Title': 'Contract Parser'
                },
                json={
                    'model': 'meta-llama/llama-4-maverick:free',
                    'messages': [
                        {
                            'role': 'system',
                            'content': f'Extract these clause types: {", ".join(clause_types)}. Return valid JSON.'
                        },
                        {'role': 'user', 'content': text[:500000]}
                    ],
                    'temperature': 0.1,
                    'max_tokens': 4000
                },
                timeout=60.0
            )
            data = response.json()
            result = json.loads(data['choices'][0]['message']['content'])
            track_cost('openrouter', 'llama-4-maverick', data['usage']['prompt_tokens'], data['usage']['completion_tokens'], 0.0)
            return result

    async def _openai_extract(self, text: str, clause_types: List[str]) -> Dict:
        daily_cost = get_daily_cost()
        if daily_cost >= OPENAI_MAX_DAILY_COST:
            raise Exception(f"OpenAI daily cap reached: ${daily_cost}")
            
        client = openai.AsyncClient(api_key=OPENAI_API_KEY)
        response = await client.chat.completions.create(
            model='gpt-4o-mini',
            messages=[
                {"role": "system", "content": f"Extract clauses: {', '.join(clause_types)}. Return valid JSON with 'clauses' array."},
                {"role": "user", "content": text[:100000]}
            ],
            response_format={'type': 'json_object'},
            temperature=0.1,
            max_tokens=4000
        )
        input_cost = response.usage.prompt_tokens * 0.15 / 1_000_000
        output_cost = response.usage.completion_tokens * 0.60 / 1_000_000
        track_cost('openai', 'gpt-4o-mini', response.usage.prompt_tokens, response.usage.completion_tokens, input_cost + output_cost)
        return json.loads(response.choices[0].message.content)

    async def _ollama_extract(self, text: str, clause_types: List[str]) -> Dict:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                'http://host.docker.internal:11434/api/generate',
                json={
                    'model': 'llama3.1:8b',
                    'prompt': f'Extract clauses: {", ".join(clause_types)}\n\n{text[:8000]}',
                    'format': 'json',
                    'options': {'temperature': 0.1, 'num_predict': 4000}
                },
                timeout=300.0
            )
            data = response.json()
            result = json.loads(data['response'])
            track_cost('ollama', 'llama3.1:8b', 0, 0, 0.0)
            return result

ai_orchestrator = AIOrchestrator()
