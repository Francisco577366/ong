#!/usr/bin/env bash
set -euo pipefail

# Nombre del artefacto final
OUTPUT_ZIP="deploy.zip"

echo "Iniciando empaquetado en /export..."

# Nos aseguramos de estar en la carpeta correcta
cd /export

# Si existe un ZIP previo, lo eliminamos
if [[ -f "$OUTPUT_ZIP" ]]; then
  echo "Eliminando viejo $OUTPUT_ZIP"
  rm "$OUTPUT_ZIP"
fi

# Empaquetar todo el contenido
echo "Comprimiendo archivos en $OUTPUT_ZIP..."
zip -r "$OUTPUT_ZIP" ./*

echo "Artefacto creado: /export/$OUTPUT_ZIP"
