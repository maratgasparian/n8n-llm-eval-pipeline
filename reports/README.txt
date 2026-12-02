Отчёты пайплайна сейчас пишутся сюда, только если n8n запущен с расширенным доступом к файлам:

  N8N_RESTRICT_FILE_ACCESS_TO="$HOME/.n8n-files;$HOME/Projects/n8n-llm-evals"

По умолчанию n8n разрешает запись только в ~/.n8n-files, поэтому рабочие отчёты лежат в:

  ~/.n8n-files/n8n-llm-evals/reports/

Скрипт ~/Projects/start-n8n.sh обновлён: после перезапуска n8n можно сменить report_dir в узле «1. Eval Config & Golden Dataset» на эту папку.
