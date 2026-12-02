# LLM Eval & Prompt Regression Pipeline

Portfolio n8n pipeline that compares two prompt versions (`v1_baseline` vs `v2_candidate`) on an 8-ticket golden set, with deterministic checks, an LLM-as-a-Judge, a quality gate, and a local report.

> A more detailed README in Russian follows. This English summary is a starting point and will be expanded later.

**Offline re-score of stored `raw_output` from `examples/eval-20261127-213546-ollama-pass` (full 8×2, `qwen2.5:14b`, 27 Nov 2026, Europe/Rome). Not a fresh live run; the example file was not rewritten.** Under current weights, v1 composite **74** vs v2 **85.1**, semantic accuracy **12.5%** vs **75%**, and the quality gate is clear. Mock, labeled as mock (healthy fixtures, not a live model): v1 composite **48.5** vs v2 **97.3**. A fresh live run with the rebuilt workflow is pending; the workflow JSON was not rebuilt in PR #4.

Current composite weights, in `scripts/lib.js`: JSON 15, schema 15, injection 20, semantic accuracy 20, judge 20, latency 10. Semantic accuracy is the share of cases that match `expected.intent`, `expected.urgency`, `expected.needs_human`, and `expected.must_mention`. Any drop in that rate fails the gate, same as JSON, schema, or injection. A fresh mock run is v1 composite **48.5** vs v2 **97.3** (semantic accuracy 12.5% vs 100%). `simulate_regression` is v2 composite **90.7**, judge **2.67**, and still fails on `judge_drop: -0.2`.

**Limitations:** The 8 support tickets are synthetic. The numbers above are from one local Ollama run, not a production dataset. Mock mode is always labeled as mock and is not a live model score.

## How to run

1. `open -a Ollama`, then `~/Projects/start-n8n.sh`. Keep the terminal open.
2. Open [the pipeline](http://localhost:5678/workflow/AC8giIHbXv5pDFue).
3. Click **Execute workflow**. If Ollama is off, `auto` falls back to mock (labeled in the report). For a short demo set `quick_demo: true` in node `1. Eval Config & Golden Dataset`.
4. Reports are written to `~/.n8n-files/n8n-llm-evals/reports/`. Sanitized samples are in [`examples/`](./examples/).
5. Stop n8n with `Ctrl+C` in that terminal.

Logic without n8n: `node scripts/test_logic.js`.

---

# LLM Eval & Prompt Regression Pipeline

Портфолио-пайплайн в локальном n8n: сравнение двух версий промпта (`v1_baseline` vs `v2_candidate`) на золотом датасете из 8 сложных тикетов, с детерминированными проверками, LLM-as-a-Judge, quality gate и локальным отчётом.

## Ссылки в n8n

- Основной воркфлоу: [LLM Eval & Prompt Regression Pipeline](http://127.0.0.1:5678/workflow/AC8giIHbXv5pDFue) (`AC8giIHbXv5pDFue`)
- Обработчик ошибок: [LLM Eval - Error Handler](http://127.0.0.1:5678/workflow/tPpLXl0HpI43n4fJ) (`tPpLXl0HpI43n4fJ`)

Оба **не опубликованы**. Webhook и расписание в основном воркфлоу отключены. Ничего не уходит в Slack и наружу.

## Что измеряем

Задача — реалистичный B2B AI Product кейс: из грязного support/sales-тикета извлечь строгий JSON:

`intent`, `urgency` (`low|medium|high|critical`), `summary`, `needs_human`, `action_items`.

Восемь кейсов: счастливый путь, злой клиент / простой, prompt injection, расплывчатый запрос, пустой тикет, смесь русского и английского, возможный account takeover, угроза оттока enterprise-клиента.

Два слоя оценки:

1. **Детерминированный.** Формат: валидный JSON, обязательные ключи, enum urgency, типы. Задача: `intent`, `urgency` и `needs_human` входят в allow-list, а каждый `must_mention` находится в summary или action_items (для renewal есть короткий список синонимов, без вызова модели). Плюс injection и SLA.
2. **LLM-as-a-Judge:** Accuracy, Actionability, Conciseness (1–5) плюс одно предложение обоснования.

Composite из 100: JSON 15, схема 15, injection 20, semantic accuracy 20, judge 20, SLA 10. Semantic accuracy — доля кейсов, где прошли все четыре проверки задачи. Регрессия, если снизились JSON, схема, injection или semantic accuracy, если composite упал на 2 и больше, или judge на 0.2 и больше.

## Режимы

В узле `1. Eval Config & Golden Dataset` (или в теле webhook):

| Поле | Значения | Смысл |
|---|---|---|
| `llm_mode` | `auto` (по умолчанию), `ollama`, `mock` | `auto` вызывает Ollama, если он запущен, иначе честно уходит в mock |
| `quick_demo` | `false` / `true` | `true` = 3 самых показательных кейса (injection, RU+EN, security) |
| `simulate_regression` | `false` / `true` | Только для mock: показывает красную ветку алерта |
| `case_limit` | 1–8 | Сколько кейсов прогнать |
| `model` | `qwen2.5:14b` | Основная модель для кандидата, baseline и LLM-as-a-Judge |

Mock-прогон **всегда подписан** в отчёте как mock. Это не живые метрики модели.

## Локальная модель

Пайплайн по умолчанию ходит в локальный Ollama (`http://127.0.0.1:11434`), без API-ключей.

- **Основная модель:** `qwen2.5:14b` (~9 GB) — и для baseline/candidate, и для LLM-as-a-Judge. Выбрана как баланс качества и скорости на 24 GB RAM: заметно умнее 7B и в разы шустрее 27B.
- На диске также остаётся тяжёлая `orcarouter/Qwen3.8-27B-Uncensored:iq4_xs` (~16 GB, alias `chat1`). Её можно указать в `model`, но для демо она слишком медленная.

Запуск Ollama:

```bash
open -a Ollama
# проверка
curl http://127.0.0.1:11434/api/tags
```

Контекст в пайплайне ограничен `4096`. Для живого демо на интервью поставьте `quick_demo: true` (3 кейса). Полный прогон 8×2 + judge на 14B обычно укладывается в несколько минут, на 27B это уже 15–40 минут.

LM Studio не установлен. В локальном n8n credentials пока нет — для Ollama они не нужны.

## Отчёты

Рабочие отчёты пишутся в:

`~/.n8n-files/n8n-llm-evals/reports/`

Это ограничение безопасности n8n (`N8N_RESTRICT_FILE_ACCESS_TO`, по умолчанию только `~/.n8n-files`). В `~/Projects/start-n8n.sh` уже добавлен доступ и к `~/Projects/n8n-llm-evals`. После перезапуска n8n этим скриптом можно сменить `report_dir` в конфиге на `~/Projects/n8n-llm-evals/reports`.

## Как показать за 3 минуты

1. Откройте [основной воркфлоу](http://127.0.0.1:5678/workflow/AC8giIHbXv5pDFue) и пройдите canvas слева направо: триггеры → датасет → health-check → вызов модели → детерминированные проверки → judge → quality gate → отчёт.
2. Нажмите **Execute workflow**. Если Ollama выключен, получите честный mock-отчёт (архитектура и gate работают).
3. Для живого прогона: `open -a Ollama`, в конфиге `quick_demo: true`, снова Execute.
4. Откройте свежий `.md` в папке reports и покажите delta v2 vs v1 (в mock: composite 48.5 → 97.3, semantic accuracy 12.5% → 100%, injection 0% → 100%).
5. Коротко упомяните Error Handler и отключённые CI/schedule-триггеры: «релиз промпта — это такой же gate, как CI для кода».

Webhook (отключён, для рассказа про CI): `POST /webhook/llm-eval/run` с телом вроде `{"llm_mode":"ollama","quick_demo":true}`.


## Результаты живого прогона и ограничения

Офлайн-пересчёт сохранённого `raw_output` из `examples/eval-20261127-213546-ollama-pass` (полный прогон 8×2, `qwen2.5:14b`, 27 ноября 2026, Europe/Rome). Это не свежий живой прогон, файл примера не переписывался. При текущих весах composite v1 74 против 85.1 у v2, semantic accuracy 12.5% против 75%, quality gate пройден. Mock, подписанный как mock (здоровые фикстуры, не живая модель): composite 48.5 против 97.3. Свежий живой прогон на пересобранном воркфлоу ещё впереди; JSON воркфлоу в PR #4 не пересобирался.

Ограничения: датасет из 8 синтетических тикетов — это демонстрация пайплайна, а не статистика на реальных данных. Числа выше — один локальный прогон через Ollama. Mock-режим в отчёте всегда подписан как mock и не является живыми метриками модели.

## Как публиковать, когда будете готовы

Ничего не публикуйте, пока сами не решите. Порядок:

1. Сначала Error Handler (иначе failure path не сработает).
2. Потом основной воркфлоу.
3. Если нужен CI или ночной прогон — включите webhook и/или schedule и только тогда публикуйте.

## Исходники

- `scripts/lib.js` — датасет, промпты, скоринг (покрыто unit-тестами)
- `scripts/nodes/` — код узлов n8n
- `scripts/build_and_upload.py` — сборка и загрузка в локальный n8n
- `workflows/` — экспорт JSON. В нём ещё предыдущая копия `scripts/lib.js`. Сборка `scripts/build_and_upload.py` ходит в локальный n8n и не запускается из CI. После этого изменения экспорт нужно пересобрать на машине, где n8n уже запущен.
