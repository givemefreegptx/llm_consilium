

# AI Council — Полная архитектура системы

## 🎯 Что мы строим

Система где **не-эксперт** задаёт вопрос → система создаёт **совет AI-экспертов** → они **спорят** между собой N раундов → **судья** выносит финальный вердикт с экспертными знаниями.

**Ключевое ограничение:** один спор = один LLM провайдер (все ноды используют одну и ту же модель).

---

## 🏗️ Высокоуровневая архитектура

```
┌─────────────────────────────────────────────────────────────┐
│                      FRONTEND (твой canvas)                  │
│                                                              │
│   Input → Orchestrator → Experts → Debate → Judge            │
│                                                              │
│   + Settings Modal (промпты для Orchestrator & Judge)        │
│   + Provider/Model selector                                  │
└──────────────────────────┬──────────────────────────────────┘
                           │
                    REST API / SSE
                           │
┌──────────────────────────▼──────────────────────────────────┐
│                      FASTAPI BACKEND                         │
│                                                              │
│   ┌──────────────────────────────────────────────────────┐   │
│   │                  Session Manager                      │   │
│   │   Хранит состояние спора: вопрос, эксперты,          │   │
│   │   все сообщения, текущий раунд                       │   │
│   └──────────────────────┬───────────────────────────────┘   │
│                          │                                    │
│   ┌──────────────────────▼───────────────────────────────┐   │
│   │                  Pipeline Engine                      │   │
│   │   Управляет последовательностью вызовов:             │   │
│   │   orchestrate → parallel_open → sequential_debate    │   │
│   │   → parallel_close → judge                           │   │
│   └──────────────────────┬───────────────────────────────┘   │
│                          │                                    │
│   ┌──────────────────────▼───────────────────────────────┐   │
│   │                  LLM Gateway                          │   │
│   │   (LiteLLM)                                           │   │
│   │   Единый интерфейс к любому провайдеру               │   │
│   └──────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
```

---

## 📦 Структура проекта

```
ai-council/
├── backend/
│   ├── main.py                    # FastAPI app, роуты
│   ├── config.py                  # Настройки, env vars
│   │
│   ├── models/                    # Pydantic схемы (контракты)
│   │   ├── requests.py            # Что приходит от фронта
│   │   ├── responses.py           # Что уходит на фронт
│   │   ├── llm_contracts.py       # JSON-схемы для LLM ответов
│   │   └── session.py             # Состояние сессии
│   │
│   ├── pipeline/                  # Логика pipeline
│   │   ├── engine.py              # Главный движок
│   │   ├── orchestrator.py        # Логика оркестратора
│   │   ├── expert.py              # Логика экспертов
│   │   ├── judge.py               # Логика судьи
│   │   └── prompt_builder.py      # Сборка промптов
│   │
│   ├── llm/                       # LLM Gateway
│   │   └── gateway.py             # Обёртка над LiteLLM
│   │
│   └── prompts/                   # Дефолтные промпты
│       ├── orchestrator.txt       # System prompt оркестратора
│       ├── expert.txt             # Шаблон для экспертов
│       └── judge.txt              # System prompt судьи
│
├── frontend/
│   └── index.html                 # Твой canvas UI
│
├── .env                           # API ключи
├── docker-compose.yml
└── README.md
```

---

## 📋 Контракты (JSON схемы)

Это самое важное — **как компоненты общаются друг с другом**. Каждый контракт — это Pydantic модель на бэке и TypeScript тип на фронте.

### 1. Frontend → Backend: Запуск сессии

```
POST /api/council/start

{
    "question": "Хочу сделать SaaS для задач...",
    "num_experts": 3,
    "num_rounds": 2,
    "provider": "anthropic",
    "model": "claude-sonnet-4-20250514",
    "orchestrator_prompt": "...(кастомный или null для дефолта)",
    "judge_prompt": "...(кастомный или null для дефолта)"
}
```

**Почему `provider` + `model` отдельно:** LiteLLM принимает формат `provider/model`, мы просто склеиваем. Пользователь выбирает из дропдауна.

### 2. Backend → LLM (Оркестратор): Создание экспертов

Оркестратор получает вопрос пользователя и должен вернуть **строго JSON**.

**System prompt оркестратора:**
```
Ты — оркестратор AI-совета экспертов. Твоя задача:
1. Проанализировать вопрос пользователя
2. Сформулировать профессиональную тему для дебатов
3. Определить цель дебатов
4. Создать N экспертов с уникальными ролями и точками зрения

КРИТИЧЕСКИ ВАЖНО: каждый эксперт должен иметь РАЗНУЮ перспективу
на проблему, чтобы в ходе спора вскрылись все аспекты.

Верни ответ СТРОГО в JSON формате.
```

**User message:**
```
Вопрос пользователя: "{question}"
Количество экспертов: {num_experts}

Верни JSON:
```

**Ожидаемый JSON от LLM (контракт OrchestratorOutput):**
```
{
    "topic": "Выбор технологического стека для SaaS...",
    "goal": "Определить оптимальный стек с учётом...",
    "experts": [
        {
            "id": "expert_0",
            "name": "Системный архитектор",
            "icon": "🏗",
            "personality": "Консервативный прагматик. Опирается
                           на проверенные решения. 15 лет опыта
                           в enterprise. Скептичен к хайпу.",
            "focus": "Архитектура, масштабируемость, паттерны",
            "initial_stance": "skeptical"
        },
        {
            "id": "expert_1",
            "name": "Full-stack разработчик",
            "icon": "💻",
            "personality": "Практик. Ценит скорость разработки.
                           Делал 10+ стартапов. Знает все
                           фреймворки. Любит working code > theory.",
            "focus": "DX, скорость разработки, реальные кейсы",
            "initial_stance": "optimistic"
        },
        {
            "id": "expert_2",
            "name": "DevOps инженер",
            "icon": "☁️",
            "personality": "Дотошный. Думает о том, что все забывают:
                           деплой, мониторинг, стоимость, безопасность.",
            "focus": "Инфраструктура, CI/CD, стоимость, надёжность",
            "initial_stance": "cautious"
        }
    ]
}
```

**Зачем `personality`:** это самое важное поле. Оно становится частью system prompt для каждого эксперта. Именно `personality` заставляет нейронку вести себя как конкретный специалист и **спорить** с определённой позиции. Без этого все три нейронки будут отвечать одинаково.

### 3. Backend → LLM (Эксперт): Начальная позиция (Раунд 0)

**System prompt эксперта** (собирается динамически):
```
Ты — {name}. {personality}

Твоя область экспертизы: {focus}

ПРАВИЛА:
1. Отвечай ТОЛЬКО из области своей экспертизы
2. Используй конкретные факты, цифры, названия технологий
3. Высказывай СВОЁ мнение, не пытайся угодить всем
4. Если считаешь что что-то плохая идея — скажи прямо
5. Приводи реальные примеры из практики
6. Давай actionable рекомендации

Формат ответа — JSON.
```

**User message:**
```
Тема дебатов: "{topic}"
Цель: "{goal}"

Исходный вопрос пользователя: "{question}"

Выскажи свою начальную позицию по этой теме.
Будь конкретен и профессионален.

Верни JSON:
```

**Ожидаемый JSON от LLM (контракт ExpertOpinion):**
```
{
    "position": "Рекомендую Next.js fullstack для MVP...",
    "key_points": [
        "Единый язык TypeScript на всём стеке",
        "Server Actions заменяют отдельный API",
        "Drizzle ORM + Neon = бесплатный serverless PG"
    ],
    "stance": "for",
    "confidence": 0.8,
    "concerns": [
        "Real-time функциональность ограничена",
        "Vendor lock-in на Vercel"
    ]
}
```

### 4. Backend → LLM (Эксперт): Дебаты (Раунды 1-N)

**Ключевое отличие от раунда 0:** эксперт теперь видит ВСЕ предыдущие сообщения.

**User message:**
```
Тема дебатов: "{topic}"

ПРЕДЫДУЩИЕ ВЫСКАЗЫВАНИЯ:

--- Раунд 0 (начальные позиции) ---

{expert_0_name}: {expert_0_opinion}

{expert_1_name}: {expert_1_opinion}

{expert_2_name}: {expert_2_opinion}

--- Раунд 1 ---

{expert_X_name}: {expert_X_debate_msg}
...

---

Сейчас твоя очередь. Ты видишь все предыдущие аргументы.

ТВОЯ ЗАДАЧА:
- Ответь на аргументы других экспертов
- Согласись с тем, что правильно
- Оспорь то, с чем не согласен
- Добавь НОВУЮ информацию, которую другие упустили
- Будь конкретен: цифры, примеры, технологии

Верни JSON:
```

**Ожидаемый JSON (контракт DebateMessage):**
```
{
    "reply_to": ["expert_0", "expert_2"],
    "agreements": [
        "Согласен с архитектором: модульный монолит — верный выбор"
    ],
    "disagreements": [
        "@DevOps: RLS не решает все проблемы мультитенантности..."
    ],
    "new_points": [
        "Никто не упомянул модель данных задач. Fractional indexing..."
    ],
    "updated_stance": "for_with_conditions",
    "message": "Полный текст сообщения эксперта..."
}
```

### 5. Backend → LLM (Судья): Вердикт

**System prompt судьи:**
```
Ты — нейтральный судья AI-совета экспертов.

Твоя задача — проанализировать ВСЮ дискуссию и создать
МАКСИМАЛЬНО ПОЛЕЗНУЮ выжимку для человека, который НЕ
является специалистом.

ПРАВИЛА:
1. Будь нейтрален — не отдавай предпочтение ни одному эксперту
2. Выдели то, в чём все согласны (это самое ценное)
3. Отметь ключевые разногласия и почему они возникли
4. Извлеки ИНСАЙТЫ — те знания, которые появились ТОЛЬКО
   благодаря спору (не были бы получены одним запросом)
5. Составь конкретный план действий
6. Пиши ПРОСТЫМ языком для неспециалиста

Формат ответа — JSON.
```

**User message:**
```
ПОЛНАЯ ДИСКУССИЯ:

Тема: "{topic}"
Цель: "{goal}"
Исходный вопрос: "{question}"

--- Раунд 0: Начальные позиции ---
{все начальные мнения}

--- Раунд 1: Дебаты ---
{все сообщения раунда 1}

--- Раунд N: Дебаты ---
{все сообщения раунда N}

--- Финальные позиции ---
{все финальные мнения}

---

Вынеси вердикт. Верни JSON:
```

**Ожидаемый JSON (контракт JudgeVerdict):**
```
{
    "decision": "Next.js Fullstack → Модульный монолит",
    "decision_explanation": "Почему именно это решение...",
    "consensus": [
        {
            "point": "TypeScript на всём стеке",
            "agreed_by": ["expert_0", "expert_1", "expert_2"],
            "why_important": "Единый язык снижает когнитивную нагрузку..."
        }
    ],
    "disagreements": [
        {
            "point": "Нужен ли свой WebSocket сервер",
            "sides": {
                "for": { "experts": ["expert_0"], "argument": "..." },
                "against": { "experts": ["expert_1"], "argument": "..." }
            },
            "judge_note": "Для MVP managed сервис лучше"
        }
    ],
    "key_insights": [
        {
            "insight": "Fractional indexing для сортировки задач",
            "source_expert": "expert_1",
            "why_valuable": "Избавляет от O(n) операций при перемещении"
        }
    ],
    "action_plan": [
        {
            "step": 1,
            "action": "Валидировать идею: landing + waitlist",
            "priority": "critical",
            "effort": "1-2 дня"
        }
    ],
    "risks": [
        {
            "risk": "Нулевой запас прочности при росте",
            "severity": "high",
            "mitigation": "Иметь план миграции с Vercel на Docker"
        }
    ],
    "summary_for_user": "Простым языком: вот что вам нужно делать..."
}
```

---

## 🔄 Pipeline Flow (порядок выполнения)

```
Шаг 1: ORCHESTRATE
  │  Вход: question + num_experts
  │  LLM call: 1 (оркестратор)
  │  Выход: topic, goal, experts[]
  │  Способ: одиночный вызов, structured JSON output
  │
  ▼
Шаг 2: PARALLEL OPENING (Раунд 0)
  │  Вход: topic + goal + question
  │  LLM calls: N (параллельно, asyncio.gather)
  │  Каждый эксперт НЕ видит других
  │  Выход: N начальных мнений
  │
  ▼
Шаг 3: SEQUENTIAL DEBATE (Раунд 1)
  │  Вход: все предыдущие сообщения
  │  LLM calls: N (последовательно, рандомный порядок)
  │  Каждый следующий видит ответ предыдущего
  │  Выход: N дебатных сообщений
  │
  ▼
Шаг 3.1: SEQUENTIAL DEBATE (Раунд 2...M)
  │  Повторяется M-1 раз
  │  Каждый раз — НОВЫЙ рандомный порядок экспертов
  │  Каждый видит ВСЕ предыдущие раунды + текущий
  │
  ▼
Шаг 4: PARALLEL CLOSING (Финальные позиции)
  │  Вход: ВСЯ история дискуссии
  │  LLM calls: N (параллельно)
  │  Каждый пишет финальную позицию
  │  Выход: N финальных мнений
  │
  ▼
Шаг 5: JUDGE
  │  Вход: ВСЯ дискуссия от начала до конца
  │  LLM call: 1 (судья)
  │  Выход: вердикт
  │
  ▼
DONE → Отправить результат на фронт
```

### Почему такой порядок

**Параллельно (Раунд 0 + Closing):** Эксперты высказываются независимо друг от друга, чтобы не было bias. Если один увидит мнение другого сразу, он подстроится. Нам нужны **независимые** начальные позиции.

**Последовательно (Дебаты):** В споре важен порядок. Каждый следующий эксперт видит что сказал предыдущий и может возразить. Это создаёт **накопление аргументов**.

**Рандомный порядок:** Чтобы не было bias от порядка. В раунде 1 порядок `[2, 0, 1]`, в раунде 2 — `[1, 2, 0]`. Кто говорит последним имеет преимущество (видит больше аргументов), поэтому меняем.

---

## 🧵 Как работает контекст (что каждый эксперт видит)

```
Раунд 0 (параллельно):
  Expert A видит: [system_prompt_A, topic, question]
  Expert B видит: [system_prompt_B, topic, question]
  Expert C видит: [system_prompt_C, topic, question]
  ↓
  Все видят ОДНО И ТО ЖЕ (без чужих мнений)


Раунд 1 (последовательно, порядок случайный: C, A, B):
  Expert C видит: [system, topic, ROUND_0_ALL, "твой ход"]
  Expert A видит: [system, topic, ROUND_0_ALL, ROUND_1_C, "твой ход"]
  Expert B видит: [system, topic, ROUND_0_ALL, ROUND_1_C, ROUND_1_A, "твой ход"]
                                                           ↑ накапливается


Раунд 2 (последовательно, порядок случайный: B, C, A):
  Expert B видит: [system, topic, ROUND_0_ALL, ROUND_1_ALL, "твой ход"]
  Expert C видит: [system, topic, ROUND_0_ALL, ROUND_1_ALL, ROUND_2_B, "твой ход"]
  Expert A видит: [system, topic, ROUND_0_ALL, ROUND_1_ALL, ROUND_2_B, ROUND_2_C, "твой ход"]


Closing (параллельно):
  Все видят: [system, topic, ALL_ROUNDS, "твоя финальная позиция"]


Judge:
  Видит: [system_judge, topic, question, ALL_ROUNDS, ALL_CLOSING, "вынеси вердикт"]
```

---

## 🔌 Backend → Frontend: Стриминг событий

Используем **Server-Sent Events (SSE)** чтобы фронт показывал ноды в реальном времени.

```
GET /api/council/{session_id}/stream

Поток событий:
```

```
event: orchestrator_start
data: {}

event: orchestrator_done
data: {"topic": "...", "goal": "...", "experts": [...]}

event: round_start
data: {"round": 0, "type": "parallel", "label": "Начальные позиции"}

event: expert_start
data: {"round": 0, "expert_id": "expert_0", "expert_name": "..."}

event: expert_chunk
data: {"expert_id": "expert_0", "chunk": "Рекомендую Next.js..."}

event: expert_done
data: {"round": 0, "expert_id": "expert_0", "opinion": {...полный JSON...}}

event: expert_done
data: {"round": 0, "expert_id": "expert_1", "opinion": {...}}

event: round_done
data: {"round": 0}

event: round_start
data: {"round": 1, "type": "sequential", "order": ["expert_2", "expert_0", "expert_1"]}

event: expert_start
data: {"round": 1, "expert_id": "expert_2"}

event: expert_chunk
data: {"expert_id": "expert_2", "chunk": "@Архитектор: согласен, но..."}

event: expert_done
data: {"round": 1, "expert_id": "expert_2", "message": {...}}

... (последовательно для каждого эксперта)

event: round_done
data: {"round": 1}

event: closing_start
data: {}

event: expert_done
data: {"phase": "closing", "expert_id": "expert_0", "opinion": {...}}

event: closing_done
data: {}

event: judge_start
data: {}

event: judge_chunk
data: {"chunk": "После анализа..."}

event: judge_done
data: {"verdict": {...полный вердикт...}}

event: session_done
data: {"session_id": "...", "total_tokens": 12345, "total_time": 45.2}
```

### Как фронт обрабатывает события

```
Фронт получает SSE event
     │
     ├─ orchestrator_done → Создать ноду оркестратора,
     │                       нарисовать wire от input
     │
     ├─ expert_start → Создать ноду эксперта (пустую),
     │                  нарисовать wire
     │
     ├─ expert_chunk → Обновить текст в ноде эксперта
     │                  (typewriter эффект)
     │
     ├─ expert_done → Заполнить ноду полным ответом
     │
     ├─ round_start (sequential) →
     │     Показать рамку раунда,
     │     создать debate-ноды последовательно
     │
     ├─ judge_done → Создать ноду вердикта,
     │               показать bottom bar
     │
     └─ session_done → Всё готово
```

---

## ⚙️ Настройка промптов (Settings Modal)

На фронте будет кнопка ⚙️ которая открывает модалку:

```
┌─────────────────────────────────────────────────┐
│  ⚙️ Настройки промптов                          │
│─────────────────────────────────────────────────│
│                                                  │
│  ОРКЕСТРАТОР                                     │
│  ┌────────────────────────────────────────────┐  │
│  │ Ты — оркестратор AI-совета экспертов.      │  │
│  │ Твоя задача:                               │  │
│  │ 1. Проанализировать вопрос пользователя... │  │
│  │ ...                                        │  │
│  └────────────────────────────────────────────┘  │
│  [Сбросить к дефолту]                            │
│                                                  │
│  СУДЬЯ                                           │
│  ┌────────────────────────────────────────────┐  │
│  │ Ты — нейтральный судья AI-совета.          │  │
│  │ Проанализируй ВСЮ дискуссию...             │  │
│  │ ...                                        │  │
│  └────────────────────────────────────────────┘  │
│  [Сбросить к дефолту]                            │
│                                                  │
│  ПРОВАЙДЕР                                       │
│  [OpenAI     ▼] [gpt-4o        ▼]               │
│                                                  │
│  [💾 Сохранить]                                  │
└─────────────────────────────────────────────────┘
```

**Хранение:** localStorage на фронте. При старте сессии передаются в `POST /api/council/start` в полях `orchestrator_prompt` и `judge_prompt`. Если null — бэкенд использует дефолтные из файлов `prompts/*.txt`.

---

## 🔑 Принуждение LLM к JSON

Как гарантировать что LLM вернёт валидный JSON:

### Способ 1: Structured Output (OpenAI, Anthropic)

OpenAI и Anthropic поддерживают `response_format: { type: "json_object" }`. LiteLLM тоже это поддерживает через параметр `response_format`.

### Способ 2: Промпт-инжиниринг + парсинг

Для моделей без native JSON mode:

```
В конце промпта:

Верни ответ СТРОГО в формате JSON.
Не добавляй markdown, пояснения или текст вне JSON.
Начни ответ с символа { и закончи символом }
```

На бэкенде — парсер который:
1. Ищет первый `{` и последний `}`
2. Пытается `json.loads()`
3. Если не валидно — просит LLM исправить (retry с feedback)

### Способ 3: Instructor (рекомендуемый для opensource)

Библиотека `instructor` — обёртка которая force-ит Pydantic модели из LLM. Работает с LiteLLM.

```
Ты передаёшь Pydantic модель → instructor добавляет
JSON schema в промпт → парсит ответ → валидирует →
если ошибка → автоматически retry с описанием ошибки
```

Это самый надёжный способ для opensource продукта.

---

## 📊 Модель сессии (состояние)

```
Session {
    id: uuid
    status: "orchestrating" | "round_0" | "debating" |
            "closing" | "judging" | "done" | "error"
    created_at: datetime
    
    // Входные данные
    question: string
    num_experts: int
    num_rounds: int
    provider: string
    model: string
    orchestrator_prompt: string (кастомный или дефолт)
    judge_prompt: string (кастомный или дефолт)
    
    // Результат оркестратора
    topic: string
    goal: string
    experts: Expert[]
    
    // Все сообщения (append-only лог)
    messages: Message[]
    
    // Результат
    verdict: JudgeVerdict | null
    
    // Метрики
    total_tokens: int
    total_time_seconds: float
}

Expert {
    id: string
    name: string
    icon: string
    personality: string
    focus: string
    system_prompt: string  ← собирается из personality + focus
}

Message {
    id: uuid
    round: int
    phase: "opening" | "debate" | "closing"
    expert_id: string
    order_in_round: int
    content: ExpertOpinion | DebateMessage
    tokens_used: int
    timestamp: datetime
}
```

---

## 🛣️ API Endpoints

```
POST   /api/council/start           → Создать сессию, запустить pipeline
GET    /api/council/{id}/stream      → SSE стрим событий
GET    /api/council/{id}/status      → Текущий статус сессии
GET    /api/council/{id}/messages    → Все сообщения (для копирования)
GET    /api/council/{id}/export      → Markdown экспорт всей дискуссии
DELETE /api/council/{id}             → Удалить сессию

GET    /api/providers                → Список доступных провайдеров и моделей
GET    /api/prompts/defaults         → Дефолтные промпты (orchestrator, judge)
```

---

## 🎨 Что меняется на фронте

```
Текущий flow (моки):
  Input → [моковые данные] → Рисуем ноды

Новый flow (реальный):
  Input → POST /api/council/start
       → EventSource(/api/council/{id}/stream)
       → На каждый SSE event:
            создаём ноду / рисуем wire / заполняем текст
```

Фронту нужно добавить:
1. **Settings модалку** (промпты + провайдер)
2. **SSE клиент** вместо моковых данных
3. **Copy кнопку** на каждой ноде (вызов `/api/council/{id}/messages`)
4. **Loading состояния** (пульсирующие ноды пока LLM думает)
5. **Error handling** (если LLM упал — показать ошибку в ноде)

---

## 📐 Диаграмма sequence

```
User          Frontend         Backend         LiteLLM        LLM
  │               │               │               │            │
  │──вопрос──────►│               │               │            │
  │               │──POST /start─►│               │            │
  │               │◄──session_id──│               │            │
  │               │──GET /stream─►│               │            │
  │               │               │               │            │
  │               │               │──orchestrate──►│───────────►│
  │               │               │◄──────────────┤◄───json────│
  │               │◄─SSE:orch_done│               │            │
  │   [рисуем     │               │               │            │
  │    ноду]      │               │               │            │
  │               │               │──expert_0────►│───────────►│
  │               │               │──expert_1────►│───────────►│  ← параллельно
  │               │               │──expert_2────►│───────────►│
  │               │               │◄──────────────┤◄───────────│
  │               │◄─SSE:expert*3─│               │            │
  │   [рисуем     │               │               │            │
  │    3 ноды]    │               │               │            │
  │               │               │               │            │
  │               │               │  shuffle order │            │
  │               │               │──debate_C─────►│───────────►│  ← sequential
  │               │◄─SSE:expert_C─│◄──────────────┤◄───────────│
  │               │               │──debate_A─────►│───────────►│
  │               │◄─SSE:expert_A─│◄──────────────┤◄───────────│
  │               │               │──debate_B─────►│───────────►│
  │               │◄─SSE:expert_B─│◄──────────────┤◄───────────│
  │               │               │               │            │
  │               │               │  (repeat for N rounds)     │
  │               │               │               │            │
  │               │               │──closing_all──►│───────────►│  ← параллельно
  │               │               │◄──────────────┤◄───────────│
  │               │◄─SSE:closing──│               │            │
  │               │               │               │            │
  │               │               │──judge────────►│───────────►│
  │               │               │◄──────────────┤◄───────────│
  │               │◄─SSE:verdict──│               │            │
  │               │               │               │            │
  │   [показываем │◄─SSE:done─────│               │            │
  │    вердикт]   │               │               │            │
```

---

## 🎯 Итого: что нужно сделать

### Бэкенд (FastAPI)

| # | Задача | Описание |
|---|--------|----------|
| 1 | Pydantic модели | Все контракты из этого документа |
| 2 | LLM Gateway | Обёртка LiteLLM + instructor для JSON |
| 3 | Prompt Builder | Сборка промптов из шаблонов + данных сессии |
| 4 | Pipeline Engine | Логика orchestrate → parallel → sequential → judge |
| 5 | SSE endpoint | Стриминг событий на фронт |
| 6 | Session Manager | In-memory хранение сессий (потом можно Redis) |

### Фронт (Canvas)

| # | Задача | Описание |
|---|--------|----------|
| 1 | Settings Modal | Промпты + провайдер/модель |
| 2 | SSE Client | Подписка на события, создание нод |
| 3 | Loading states | Пульсирующие ноды |
| 4 | Error handling | Ошибки в нодах |
| 5 | Copy per node | Кнопка на каждой ноде |


