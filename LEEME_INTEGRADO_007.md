# Imaquina Slicer · Integrado 7 · 0.1.0

Esta actualización se instala sobre tu Imaquina Slicer actual (0.0.2 a 0.0.6). Conserva los registros y las impresoras del Monitor. No necesitas reinstalar Python ni exportar perfiles JSON.

## Instalación

1. Cierra Imaquina Slicer y cualquier laminador abierto desde él.
2. Ejecuta `Imaquina_Slicer_Integrado_007_Actualizar.exe`.
3. Espera mientras instala el motor y sus perfiles. Este paquete es más grande que los reparadores anteriores: incluye OrcaSlicer 2.5.3 para Windows x64.
4. La instalación prueba el servicio, la interfaz y un laminado real del proyecto de referencia con datos aislados. No contacta impresoras ni inicia una impresión. Si falla, conserva un registro y restaura la versión anterior.
5. Pulsa **Abrir Slicer**.

## Probar tu archivo

1. En **Preparar**, pulsa **Abrir proyecto** y selecciona tu 3MF.
2. Selecciona la impresora **lava / U1**. Deben aparecer `BASE_TODO_NEGRO` y `BORDE_FUCSIA_SOLIDO_1MM`.
3. Revisa el perfil de máquina y boquilla, el proceso y los materiales. Los perfiles incluidos aparecen en listas, sin rutas manuales.
4. Revisa la correspondencia física: la referencia asigna negro a T4 y fucsia a T1. Los colores del archivo no certifican qué rollo está colocado en la impresora.
5. Si quieres mantener 0,12 mm, deja marcada la opción de conservar los ajustes de diseño.
6. Marca la revisión de boquilla, materiales y slots y pulsa **Laminar para esta impresora**.
7. Al terminar, usa **Ver capas**, **Guardar G-code**, **Guardar 3MF** o **Enviar a impresora**.
8. **Abrir proyecto preparado en Orca** abre el proyecto de destino en el motor incluido si necesitas ajustar opciones avanzadas.

Cada impresora tiene sus propios perfiles, trabajos y archivos de resultado. Se puede laminar para otra impresora mientras un trabajo independiente está en ejecución.

## Qué cambia al elegir otra impresora

El sistema lee geometría, componentes, posiciones y asignaciones de material. Genera un proyecto nuevo con el perfil de máquina de destino y sus códigos de inicio, fin y cambio de herramienta. El G-code anterior del archivo no se envía ni se reutiliza. El original se conserva.

La opción de conservar ajustes transfiere altura de capa, primera capa, paredes, capas superiores e inferiores, relleno, soportes, brim, costura y alisado cuando están presentes. Las velocidades, temperaturas, retracciones y límites proceden de los perfiles elegidos para el destino. No es una conversión de todos los parámetros propietarios.

La Ender-3 V3 KE de un solo slot recibe un material y un color para todas las piezas; la interfaz lo advierte. No realiza multicolor automático con un único extrusor sin sistema de cambio.

## Transferencia a las máquinas

| Conexión | Implementado en esta entrega | Validación física |
|---|---|---|
| U1 / Moonraker | Subir G-code; opcional solicitar inicio con lectura reciente de impresora disponible | Pendiente en tu U1 |
| Flashforge / AD5X | Transferencia HTTP local; iniciar y revisar slots desde la impresora | Pendiente; requiere acceso LAN permitido por firmware |
| Ender-3 V3 KE / Creality | Transferencia HTTP; iniciar desde la impresora | Pendiente en tu KE |
| Bambu Lab | Transferencia 3MF por FTPS LAN; iniciar desde la impresora o Bambu Studio | Pendiente; depende de permisos y firmware |

No hay reintentos automáticos del envío o de una orden de inicio. Si la respuesta se pierde, el panel indica que no se confirmó y pide revisar la máquina. No repitas la impresión sin comprobarla.

## Modelos y límites

Se incluyen perfiles oficiales de Orca para U1, AD5X, Ender-3 V3 KE, A1/A1 mini y las variantes A2L/H2 con perfil exacto disponible. La lista se filtra por modelo y boquilla. P3C y H3C conservan su registro como objetivos, pero no se inventan perfiles: el panel informa cuando no hay uno incluido. Bambu no se ha probado físicamente.

La vista admite geometría STL, OBJ y 3MF con componentes y transformaciones. Esta entrega prepara y lamina proyectos de piezas con color por pieza, como la referencia. Los proyectos con pintura por triángulo o modificadores se detectan y no se aplanan silenciosamente; requieren el laminador externo para conservar esas funciones. No se promete equivalencia universal de todos los 3MF de terceros. La vista geométrica utiliza una muestra para mallas grandes; el laminado emplea la malla completa.

El visor de capas representa recorridos de extrusión del G-code generado. Tiene un límite de 180.000 segmentos; no es una simulación física ni una sincronización con una impresión en marcha. El Monitor conserva su visualización, cámaras y controles anteriores.

## Comprobaciones realizadas

- El archivo de referencia tiene 2 piezas y 2.436 triángulos, conservando transformaciones y asignaciones negro/T4 y fucsia/T1.
- El motor real OrcaSlicer 2.5.3 generó G-code para U1, AD5X, Ender-3 V3 KE y Bambu A1 en Linux. Esto valida el procesamiento y los perfiles, no la impresión física.
- Se ejecutó la interfaz real con DOM, HTTP local y canvas: importación, colores visibles, selección de perfiles, laminado real, capas, descarga y diálogo de revisión de envío.
- Se probaron cargas multipart e inicio explícito contra un servidor Moonraker de prueba, sin impresoras físicas.
- Se verifican sintaxis de PowerShell, integridad del paquete y conservación del núcleo del Monitor.
- El ejecutable de Windows y WebView2 no se ejecutaron en esta máquina de desarrollo. El actualizador hará una comprobación local del motor antes de activar la versión.

## Código y licencias

El código de Imaquina y sus pruebas acompañan esta entrega. El archivo fuente de Imaquina incluye `catalog.zip`: extráelo en una carpeta `catalog` para desarrollar. El motor se distribuye sin modificaciones bajo AGPL-3.0; ver `ORCA_LICENSE.txt` y `docs/ORCA_PROVENANCE.json` para la versión, huellas SHA-256 y fuente oficial. Se entrega también el archivo fuente original de OrcaSlicer 2.5.3. El paquete de código Imaquina omite el binario duplicado del motor; el actualizador sí lo incluye completo.
