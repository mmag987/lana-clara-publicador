#!/bin/bash
# Crea tu repositorio en GitHub, sube el publicador y activa GitHub Pages.
# Se corre UNA sola vez en tu Mac:  bash instalar.sh
set -e
cd "$(dirname "$0")"
REPO="lana-clara-publicador"

if ! command -v gh >/dev/null; then
  echo "📦 Instalando la herramienta de GitHub (gh)…"
  brew install gh
fi
if ! gh auth status >/dev/null 2>&1; then
  echo "🔑 Inicia sesión en GitHub (se abrirá tu navegador):"
  gh auth login --hostname github.com --git-protocol https --web
fi
gh auth setup-git
DUENO=$(gh api user --jq .login)

if [ ! -d .git ]; then
  git init -q -b main
  git add -A
  git -c user.name="$DUENO" -c user.email="$DUENO@users.noreply.github.com" commit -qm "Publicador de reels de Lana Clara"
fi
git config user.name >/dev/null || git config user.name "$DUENO"
git config user.email >/dev/null || git config user.email "$DUENO@users.noreply.github.com"

if gh repo view "$DUENO/$REPO" >/dev/null 2>&1; then
  echo "ℹ️  El repositorio $DUENO/$REPO ya existe; solo subo los cambios."
  git remote get-url origin >/dev/null 2>&1 || git remote add origin "https://github.com/$DUENO/$REPO.git"
  git push -u origin main
else
  echo "☁️  Creando el repositorio público $DUENO/$REPO…"
  gh repo create "$REPO" --public --source . --push \
    --description "Publica solos los reels de Lana Clara en Instagram"
fi

echo "🌐 Activando GitHub Pages (la dirección pública de los videos)…"
gh api -X POST "repos/$DUENO/$REPO/pages" -f "source[branch]=main" -f "source[path]=/" >/dev/null 2>&1 \
  || echo "   (Pages ya estaba activo)"

echo
echo "✅ Listo: https://github.com/$DUENO/$REPO"
echo "   Videos en: https://$DUENO.github.io/$REPO/videos/"
echo "   Siguiente: crea la app de Meta (paso 3 de LEEME.md) y luego corre:  bash secretos.sh"
