---
name: imaquina-regression
description: Regresión de colores, slots, zonas pintadas, negativos, modificadores y pausas de Imaquina Slicer frente a la entrega aprobada. Úsala antes de entregar cualquier cambio que toque workflow.py, project_model.py, paint_mapping.py, profile_catalog.py, object_layout.py o la carga de "Laminar", y siempre antes de construir un instalador.
---

# Regresión aprobada de colores y slots

La gestión de colores y slots está **aprobada por el usuario** (AGENTS.md, Integrado 8 en adelante): etiquetas, controles,
colores elegidos, correspondencia de piezas y T1–Tn, persistencia, zonas pintadas que no son piezas, T1 vacío que sigue
vacío, negativos y modificadores sin material, `extruder=0` como herencia. Una regresión aquí bloquea la entrega.

## Estado de los artefactos aprobados

- El usuario aprobó una regresión con `approved_colors.json` y 132 pruebas de la entrega 020, pero **ese fixture y esas
  pruebas no venían en el instalador ni están en el equipo**. No inventes su contenido ni sus firmas.
  Si aparecen, colócalos en `tests/fixtures/approved_colors.json` y ejecútalos **sin cambiar sus firmas**.
- Mientras tanto se usa una **regresión diferencial** reproducible: la misma carga real de la interfaz se prepara con el
  código de la entrega anterior (tag git `base-020`) y con el actual, y se comparan los 3MF preparados miembro a miembro.

## Procedimiento

1. Referencia: `git worktree add ../ref_020 base-020` (una vez).
2. Servidor de sandbox iniciado (ver skill `imaquina-3d-editor`).
3. `python .claude/skills/imaquina-regression/scripts/regresion.py` desde la raíz del repositorio:
   - captura las cargas desde la interfaz real (`tests/e2e/capturar_cargas.py`: 7 archivos × placas × U1/AD5X/KE),
   - prepara cada carga con 020 y con la versión actual, sin editar y con una edición que 020 ya admitía,
   - compara con `PYTHONHASHSEED=0`.
4. Criterio: **0 diferencias** y los mismos rechazos (mismo mensaje) en ambas versiones.

## Hallazgos conocidos (no son regresiones; no corregir sin pedirlo)

- `profile_catalog.py:175` construye las claves de filamento desde un `set`: el orden de claves de
  `project_settings.config` varía con la semilla de hash de Python. El contenido es idéntico y Orca lo lee por clave.
  Por eso la comparación fija `PYTHONHASHSEED=0`.
- Un 3MF con color `#RRGGBBAA` (p. ej. `#FFFFFFFF`) se rechaza al laminar ("Selecciona perfil y color para cada slot
  utilizado") hasta que el usuario elige el color. Viene de 020 y afecta a la lógica de color aprobada: se informa, no se toca.
- Las copias (instancias) son nuevas en 022: su pintura y slots se verifican con `tests/e2e/e2e_motor.py`
  (herramientas por objeto idénticas entre original y copia en el G-code).
