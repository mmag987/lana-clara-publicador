#!/bin/bash
# Guarda tus claves como secretos de GitHub (nunca quedan en el código ni en el chat)
# y hace una corrida de prueba que no publica nada.   Uso:  bash secretos.sh
set -e
cd "$(dirname "$0")"

echo "1) Pega tu token de Instagram (no se verá mientras lo pegas) y presiona Enter:"
gh secret set IG_TOKEN

echo
echo "2) Pega tu token de GitHub para renovar el de Instagram (paso 5 de LEEME.md)."
echo "   Si todavía no lo tienes, presiona Ctrl+C y vuelve a correr esto después."
gh secret set GH_PAT

echo
echo "🧪 Corrida de prueba (no publica nada)…"
gh workflow run publicar.yml -f prueba=true
sleep 8
gh run watch "$(gh run list --workflow publicar.yml --limit 1 --json databaseId --jq '.[0].databaseId')" --exit-status \
  && echo "✅ Todo bien: token válido y videos en línea." \
  || echo "❌ Algo falló. Abre la pestaña Actions de tu repositorio para ver el detalle."
