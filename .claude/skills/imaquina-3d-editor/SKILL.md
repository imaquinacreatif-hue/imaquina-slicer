---
name: imaquina-3d-editor
description: Trabajar en el editor 3D de Imaquina Slicer (selección, mover/rotar/escalar, apoyar cara, copias, deshacer, cámara, cama a escala, aviso fuera de volumen) y verificarlo con pruebas reales. Úsala al tocar web/editor3d.js, web/model_viewer.js, web/transform_core.js, object_layout.py o el flujo de transformaciones hacia Orca.
---

# Editor 3D de Imaquina

## Arquitectura (022)

- **Modelo único de datos**: `state.form.objectEdits[clave] = {position, rotation (grados, R = Rz·Ry·Rx), scale (local), deleted}`
  y `state.form.objectCopies = [{id:'cN', source:clave, plate}]`. Clave de copia: `fuente~cN`.
  Coordenada de mundo: `world = R·S·(q − anchor) + position`, con `anchor` = centro inferior de la caja imprimible.
- **Un solo núcleo matemático** en JS (`web/transform_core.js`) y Python (`object_layout.py`), con paridad comprobada
  por vectores compartidos (`tests/fixtures/transform_vectors.json`, tolerancia 1e-6). Si cambias uno, cambia el otro
  y regenera los vectores con `node --test tests/js/transform_core.test.cjs`.
- **Visor** (`web/model_viewer.js`): búferes en milímetros, matriz de modelo por instancia como uniform (no se
  reconstruyen mallas al editar: `dataset.meshBuilds` no debe cambiar), picking GPU por color (`pickGPU`), rayo
  CPU solo sobre la instancia elegida (`rayHit`, apoyar cara). Proyección **diestra** (`dataset.handedness='right'`).
- **Editor** (`web/editor3d.js`, `window.ImaquinaEditor`): manipuladores en un overlay 2D, historial de 200 pasos con
  un paso por gesto, atajos de Orca 2.5.3, panel numérico compacto, aviso fuera de volumen con acciones correctivas.
- **Copias**: comparten malla, pintura, negativos, modificadores, slots y zonas (como instancias de Orca).
  `object_layout.inherit_assignments` hereda slot y zonas de la fuente salvo asignación explícita.
- **Laminado ligado a la disposición**: `ImaquinaEditor.layoutSignature()` viaja en la carga de preparar y queda en
  `report.layoutSignature`. `jobCurrent()` en `app.js` solo permite Enviar/Ver capas con la firma vigente.
- Tras mover, girar o escalar, cada objeto queda apoyado en la cama (como `ensure_on_bed` de Orca; sin objetos hundidos).

## Reglas que no se negocian

- No cambiar el panel derecho ni la lógica de colores/slots (ver skill `imaquina-regression`).
- El clic en una pieza del visor abre manipuladores, **no** la inspección de filamento (reservada a Colores por pieza).
- Atajos: M mover, R rotar, S escalar, F apoyar cara, Esc deseleccionar, Supr eliminar, Ctrl+Z/Ctrl+Y, Ctrl+A,
  Ctrl+K o + duplicar, − quitar instancia, Ctrl+0…6 vistas, flechas 10 mm (Mayús 1 mm), RePág/AvPág ±45°.
  Solo un diálogo **modal** bloquea los atajos; los avisos flotantes no.
- Nunca reconstruir mallas durante un arrastre; nunca reescribir el 3MF original.

## Verificación

1. Arranca el servidor aislado (sandbox, sin workers):
   `python tools/dev/dev_server.py --port 8799` (o la configuración `imaquina-dev` de `.claude/launch.json`).
2. Ejecuta `python .claude/skills/imaquina-3d-editor/scripts/verificar_editor.py` desde la raíz del repositorio.
   Corre: pruebas unitarias JS y Python (paridad), quiralidad (F legible), E2E del editor con ratón y teclado reales
   (40 comprobaciones) y rendimiento con modelos grandes. Usa el Python de pruebas con Playwright
   (`IMAQUINA_PY_PRUEBAS`, por defecto `../.venv-pruebas/Scripts/python.exe`).
3. Revisa las capturas en `../pruebas/salida/` (e2e_*.png, espejo_F_superior.png) antes de declarar nada.

Ayudas de prueba de solo lectura: `ImaquinaEditor.debug()`, `ImaquinaEditor.probe(puntos)` (posiciones en pantalla de
centros, ejes, anillos y asas), `ImaquinaEditor.pickAt(x,y)`.
