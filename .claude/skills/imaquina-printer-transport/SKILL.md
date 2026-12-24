---
name: imaquina-printer-transport
description: Reglas y pruebas seguras para impresoras y conectores de Imaquina (Snapmaker U1/Moonraker, Flashforge AD5X y Creator 5 Pro firmware original, Creator 5 Pro OpenCreator/Moonraker, Creality Ender-3 V3 KE y unidades registradas después). Úsala al tocar print_transport.py, flashforge_*.py, monitor_core, el diálogo de envío, o al validar que una mejora llega a todas las impresoras.
---

# Impresoras y transporte

## Seguridad (obligatorio)

- **Nunca** enviar órdenes reales de impresión en pruebas ni pulsar "Enviar a impresora" en automatizaciones.
  Las pruebas solo comprueban si el botón está habilitado o bloqueado.
- No repetir automáticamente un inicio de impresión incierto.
- Trabajar siempre en el **sandbox**: `tools/dev/dev_server.py` redirige `LOCALAPPDATA` e `IMAQUINA_SLICER_DATA`
  y arranca con `--no-workers` (sin conexiones a impresoras). La recuperación de arranque puede **mover** datos del
  `%LOCALAPPDATA%\ImaquinaPrint\datos` real: nunca arranques el código de trabajo contra datos reales.
- Impresoras de prueba con IPs de documentación `192.0.2.x` (RFC 5737, no enrutables) sembradas con
  `python tools/dev/seed_sandbox.py`. El puente solo acepta red local o loopback al registrar desde la interfaz;
  para una unidad nueva de prueba usa `127.0.0.2` (nada escucha ahí).
- **AD5X E0029 sigue pendiente**: no declararlo corregido sin evidencia física (diagnóstico de envío del intento
  fallido, 3MF/G-code, firmware y modo de conexión).

## Matriz obligatoria

Cualquier mejora común se aplica mediante lógica compartida a todas las familias y a las unidades que se registren
después: U1 (moonraker), AD5X (flashforge), Creator 5 Pro original (flashforge), Creator 5 Pro OpenCreator (moonraker),
Ender-3 V3 KE (creality). Cada protocolo usa sus propios comandos; no copiar comandos entre protocolos.

## Verificación

Con el servidor de sandbox iniciado, desde la raíz del repositorio:

`python .claude/skills/imaquina-printer-transport/scripts/matriz_impresoras.py`

1. Comprueba que el sandbox solo contiene IPs de prueba (192.0.2.x o loopback) antes de nada.
2. Ejecuta `tests/e2e/e2e_impresoras.py`: registra una unidad nueva, y para cada impresora usa la cama real de su perfil,
   gira y mueve el modelo, lamina con Orca 2.5.3, compara el perímetro exterior del G-code con el editor
   (tolerancia 0,8 mm; resultado típico 0,208 mm = media anchura de línea) y verifica que editar bloquea el envío.
