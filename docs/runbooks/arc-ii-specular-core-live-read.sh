#!/bin/bash
# Arc II live read for SPECULAR-CORE. READ ONLY.
# Run inside WSL Ubuntu on SPECULAR-CORE. It changes nothing: no restarts,
# no pulls, no config edits, no workflow dispatch. It prints no secret values.
# It writes one report file. Paste that file back into the Arc II thread.
#
# Questions answered:
#   Q1 Which model does each route actually serve right now?
#   Q2 Which embedding model and collection does each retrieval service use?
#   Q3 Does the Hermes voice proxy still advertise the name llama3.1:8b?
#   Q4 Which wake word is the satellite actually using?
#   Q5 What is on the GPU right now (context for the voice stall question)?
set -eu

# PART 0: report file
STEP=0.1
REPORT="$HOME/arc-ii-live-read-$(date +%Y%m%d-%H%M%S).txt"
echo "Arc II live read, started $(date -Is)" > "$REPORT"
echo "host: $(hostname)" >> "$REPORT"

# PART 1: Q1 models actually served
echo "## PART 1 models" >> "$REPORT"
TMP_JSON="$(mktemp)"
echo "# Ollama resident models (names and VRAM only)" >> "$REPORT"
curl -s --max-time 10 -o "$TMP_JSON" http://127.0.0.1:11434/api/ps || echo "ollama ps failed" >> "$REPORT"
python3 -c 'import json,sys; d=json.load(sys.stdin); [print(m.get("name"), "size_vram=", m.get("size_vram")) for m in d.get("models",[])]' < "$TMP_JSON" >> "$REPORT" || echo "ollama ps unreadable" >> "$REPORT"
echo "# Ollama installed model names" >> "$REPORT"
curl -s --max-time 10 -o "$TMP_JSON" http://127.0.0.1:11434/api/tags || echo "ollama tags failed" >> "$REPORT"
python3 -c 'import json,sys; d=json.load(sys.stdin); [print(m.get("name")) for m in d.get("models",[])]' < "$TMP_JSON" >> "$REPORT" || echo "ollama tags unreadable" >> "$REPORT"
echo "# llama.cpp server model list (port 8095 per the concierge doc)" >> "$REPORT"
curl -s --max-time 10 -o "$TMP_JSON" http://127.0.0.1:8095/v1/models || echo "llama.cpp models failed" >> "$REPORT"
python3 -c 'import json,sys; d=json.load(sys.stdin); [print(m.get("id")) for m in d.get("data",[])]' < "$TMP_JSON" >> "$REPORT" || echo "llama.cpp models unreadable or needs auth" >> "$REPORT"
rm -f "$TMP_JSON"
echo "# Hermes voice proxy: HTTP status only, no auth sent" >> "$REPORT"
curl -s --max-time 10 -o /dev/null -w "8642 /v1/models status %{http_code}\n" http://127.0.0.1:8642/v1/models >> "$REPORT" || echo "8642 unreachable" >> "$REPORT"
curl -s --max-time 10 -o /dev/null -w "8643 /v1/models status %{http_code}\n" http://127.0.0.1:8643/v1/models >> "$REPORT" || echo "8643 unreachable" >> "$REPORT"

# PART 2: Q2 retrieval services
echo "## PART 2 retrieval" >> "$REPORT"
echo "# Running containers: name, image, ports" >> "$REPORT"
docker ps --format '{{.Names}} | {{.Image}} | {{.Ports}}' >> "$REPORT"
# STEP 2.2: only these variable NAMES are read, and only their values for the
# allowlist below. Secrets are not in the allowlist.
for NAME in ramone-memory atlas-corpus ollama-rag-kit ramone-rag; do
  echo "# env allowlist for container $NAME" >> "$REPORT"
  docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$NAME" 2>/dev/null | grep -E '^(EMBED_MODEL|EMBEDDING_MODEL|COLLECTION_NAME|CHROMA_COLLECTION|CHAT_MODEL|GENERATION_MODEL|SUMMARY_MODEL|OLLAMA_MODEL|LLM_MODEL)=' >> "$REPORT" || echo "container $NAME not found or no allowlisted variables" >> "$REPORT"
done

# PART 3: Q3 does the voice proxy still map or advertise llama3.1:8b
echo "## PART 3 proxy alias" >> "$REPORT"
grep -n "llama3.1" /mnt/l/ramone-voice/hermes-voice-proxy/app.py >> "$REPORT" || echo "no llama3.1 reference in proxy app.py" >> "$REPORT"
grep -rn "llama3.1" /mnt/l/ramone-voice/config/configuration.yaml >> "$REPORT" || echo "no llama3.1 reference in HA configuration.yaml" >> "$REPORT"

# PART 4: Q4 wake word in use
echo "## PART 4 wake word" >> "$REPORT"
ls /mnt/l/ramone-voice/custom-wake-words >> "$REPORT"
docker inspect -f '{{.Name}} cmd: {{.Config.Cmd}}' wyoming-openwakeword >> "$REPORT" || echo "wyoming-openwakeword container not found" >> "$REPORT"
# STEP 4.3: the Windows satellite command line. Review the file before sharing.
# The grep keeps only the wake word and device flags.
powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { \$_.CommandLine -match 'wyoming|run-ramone|start-ramone' } | ForEach-Object { \$_.CommandLine }" 2>/dev/null | grep -oE '(-WakeWordName|--wake-word-name) +[A-Za-z0-9_.-]+|-SoundDeviceIndex +-?[0-9]+' >> "$REPORT" || echo "satellite command line not readable from WSL" >> "$REPORT"

# PART 5: Q5 GPU context
echo "## PART 5 GPU" >> "$REPORT"
nvidia-smi --query-gpu=name,memory.used,memory.total,utilization.gpu --format=csv >> "$REPORT"
nvidia-smi --query-compute-apps=process_name,used_memory --format=csv >> "$REPORT" || echo "no compute apps listed" >> "$REPORT"

# PART 6: finish
echo "Arc II live read finished $(date -Is)" >> "$REPORT"
echo "Report written to $REPORT"
echo "# MANUAL: open the report, confirm no secret value is in it, then paste it into the Arc II thread."
