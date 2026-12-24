---
name: imaquina-release-validation
description: Construir, validar e instalar de prueba una entrega de Imaquina Slicer para Windows x64 (instalador completo en partes, matriz requisito→evidencia, límites honestos). Úsala antes de declarar terminada cualquier revisión o de entregar un instalador.
---

# Validación de entrega

## Orden obligatorio

1. Todo confirmado en git (el instalador se construye desde un commit, no desde el árbol de trabajo).
2. Pruebas previas en verde, con sus salidas guardadas en `../pruebas/salida/`:
   - skill `imaquina-3d-editor` (`verificar_editor.py`),
   - skill `imaquina-regression` (`regresion.py`, 0 diferencias),
   - skill `imaquina-printer-transport` (`matriz_impresoras.py`),
   - `tests/e2e/e2e_motor.py` con al menos un archivo de un color y uno pintado con negativos/modificadores.
3. Construir desde el instalador aprobado anterior (conserva byte a byte Python, wheels con hash, WebView2, VC++,
   .NET, modelos y lanzador):
   `python tools/dev/construir_instalador.py --anterior <instalador_020.exe> --salida <carpeta>`
4. Validar sin ejecutar: `python .claude/skills/imaquina-release-validation/scripts/validar_instalador.py <exe> --partes`
5. Instalación real en Windows **aislada** (no tocar los datos del usuario): ver `scripts/instalar_aislado.ps1`.
   Redirige `LOCALAPPDATA` a una carpeta de prueba, ejecuta el `setup_worker.ps1` extraído del propio EXE (mismo
   camino que el instalador gráfico, incluida su comprobación con laminado real) y comprueba el informe `passed`.
6. Documentar la matriz requisito→evidencia con rutas a los JSON/capturas y los límites.

## Reglas de honestidad

- No declarar nunca 100 %. Distinguir: navegador (Chromium de Playwright, no WebView2), motor (CLI Orca 2.5.3 real),
  empaquetado (validación estructural), instalación en Windows (aislada, este equipo) y hardware (no probado).
- AD5X E0029: pendiente sin evidencia física.
- Si un artefacto aprobado falta (p. ej. `approved_colors.json`), decirlo y explicar el sustituto usado.
- No enviar órdenes reales a impresoras en ninguna prueba.
