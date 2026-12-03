Pipeline reports are written here only when n8n is started with extended file access:

  N8N_RESTRICT_FILE_ACCESS_TO="$HOME/.n8n-files;$HOME/Projects/n8n-llm-evals"

By default n8n allows writes only under ~/.n8n-files, so working reports live in:

  ~/.n8n-files/n8n-llm-evals/reports/

~/Projects/start-n8n.sh is already updated: after you restart n8n, you can point report_dir in the node "1. Eval Config & Golden Dataset" at this folder.
