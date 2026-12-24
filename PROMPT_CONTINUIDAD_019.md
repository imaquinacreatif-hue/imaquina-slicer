# Estado actualizado de continuidad — entrega 019

La base más reciente es Imaquina_Slicer_Integrado_019_Codigo_y_Pruebas.zip, Library ID libfile_62dae540aa80819182574cdc6d62ac6c, entrega final versión 3. Recuperar su versión actual y leer AGENTS.md, README.md y docs/VALIDACION_019.json. Los instaladores se llaman Imaquina_Slicer_Integrado_019_Parte_1.zip e Imaquina_Slicer_Integrado_019_Parte_2.zip. La 018 descrita abajo queda como antecedente, no como base preferente.

Se implementaron los puntos 1–6 y se comprobó la vista grande completa. El punto 7 incorpora caché y reducción de memoria, pero la primera carga de casos enormes sigue siendo costosa y la velocidad Windows no se midió. El punto 8 incorpora transporte streaming con 100-continue real, variantes AD5X/Creator 5, diagnóstico y reintento manual explícito: la recepción e inicio físicos en AD5X siguen pendientes. El usuario confirmó que la 018 no dejaba el archivo en memoria. No declarar ese problema cerrado por las pruebas locales.

Validación: 128 casos, 127 aprobados y uno omitido; motor real Linux y navegador, sin prueba de ejecución Windows ni hardware. El caso grande tiene 8.821.152 recorridos y 1.129 capas, sin truncamiento, con torre y volumen. El búfer GPU directo ocupa unos 318 MB frente a unos 3,17 GB estimados de la expansión anterior. En renderizado por software la vista completa tomó unos 211 s: no prometer carga instantánea. Mantener la regla estricta para todas las impresoras actuales/futuras y no romper lo aprobado.

El contrato original y el historial de recuperación siguen abajo para conservar el contexto. Si el usuario reporta otro fallo, diagnosticar esa evidencia desde la 019 y entregar los cambios necesarios con reporte punto por punto.

---

# Prompt de continuidad — Imaquina Slicer, revisión 019

Continúa desde la entrega final 018 y prepara el instalador completo Windows x64 de la siguiente revisión. El usuario ya autorizó las ocho correcciones siguientes. Primero recibió este contexto; después deben implementarse y entregarse con un informe punto por punto.

## Recuperación y base

Proyecto local de Studio Imaquina Créatif: una aplicación para modelos, placas, perfiles, materiales/cabezales físicos, laminado con OrcaSlicer y envío a distintas impresoras. La 018 utiliza el motor CLI oficial OrcaSlicer 2.5.3. La integración de la interfaz nativa completa de Orca a nivel de código fuente sigue pendiente; no presentar el visor propio como ese editor ni obligar a guardar/reimportar desde otro programa.

Archivos guardados:
- Imaquina_Slicer_Integrado_018_Codigo_y_Pruebas.zip: libfile_6e60185d19548191a3410613b3a940b9; entrega final versión 3. Recuperar su versión actual y leer AGENTS.md.
- Imaquina_Slicer_Integrado_018_Parte_1.zip: libfile_94253d47b1c88191bb6f6b4b22ad85cd.
- Imaquina_Slicer_Integrado_018_Parte_2.zip: libfile_b350c0a44d3081919d6f73da7b8ab8b2.
- LEEME_INSTALADOR_COMPLETO_018.md: libfile_59b4ce6d5ee08191b34b50486f9cf539.
- Imaquina_Slicer_Instrucciones_Permanentes_AGENTS.md: libfile_6f1cc9f1f70c8191b9903727a43783bd.

No depender de copias temporales: el entorno se ha reiniciado y perdido trabajo anteriormente. Guardar puntos de recuperación duraderos durante el desarrollo y antes de pruebas largas y empaquetado.

## Regla estricta y elementos aprobados

TODAS las mejoras comunes deben aplicarse a TODAS las impresoras registradas y futuras unidades, mediante componentes compartidos y adaptadores adecuados. Incluir U1, AD5X, Creator 5 Pro original y OpenCreator/Moonraker, Ender-3 V3 KE, Bambu y conectores admitidos. No limitarse al modelo usado en la prueba. No inventar compatibilidad para protocolos desconocidos; una prueba física pendiente no permite omitir la implementación para otro modelo.

Conservar el panel derecho, perfiles, colores y cabezales/slots físicos por pieza y zona pintada. T1 vacío permanece vacío, sin colores inventados. Elegir únicamente slots físicos configurados, sin paleta del sistema. Mantener placas e instancias separadas, negativos y modificadores como tales, mover/escalar/eliminar objetos manteniendo sus volúmenes y negativos juntos, cambios guardados por archivo/impresora, 3MF original inmutable, pausas por capas/alturas reales con marcadores y sin duplicación, vista acumulada con volumen y opción explícita de capa individual. Conservar conexiones, cámaras y Monitor aprobados. Instalador completo sin conexión, preservando datos existentes.

## Estado real anterior

La 018 implementó texturas oficiales de camas, clic en piezas, indicadores e historial plegado. Reprodujo 4294967195 (−101 de Orca) con Starship: torre de purga cruzando una pieza; reservar espacio para la torre permitió generar G-code real. Esto NO demostró que la previsualización de ese resultado grande funcionara: el usuario sigue viendo Cargando capas atascado.

La 018 reunió 122 pruebas locales aprobadas y una omitida mediante ejecución general y repeticiones específicas. No equivale a validación Windows ni física. AD5X NO está cerrada: hubo HTTP 400 y E0029. La nueva captura muestra WinError 10053: conexión establecida anulada por software del equipo host. No atribuir automáticamente a firewall, antivirus, red o firmware.

Flashforge tiene variantes documentadas. AD5X usa campos de estación/materiales e inspección de primera capa. Creator 5/Pro original no debe recibir campos inexistentes de AD5X ni guardar correspondencias durante una carga sin arranque, porque pueden contaminar otro trabajo: asignarlas en printGcode. OpenCreator utiliza Moonraker. Verificar recepción y emitir como máximo una orden de inicio; nunca reintentar un inicio incierto automáticamente.

## Ocho requisitos actuales

1. Inicio solicitado nunca desaparece y aparece en todas las pantallas. Separar solicitud activa y confirmación posterior. Quitar la superposición global persistente; estado acotado por impresora/trabajo. Tratar reinicios, estados antiguos, error y ausencia de telemetría.
2. Cargando capas queda atascado. Diagnosticar preparación, motor, extracción, análisis G-code, transferencia y render. Probar el Starship grande, memoria, tiempos, duplicación y caché. Terminar en éxito, error visible o cancelación coherente; no esconder avisos para fingir éxito.
3. La cama tapa la parte inferior de la pieza. Mantener textura/límites y permitir inspeccionar colores inferiores mediante cara posterior, ocultación o transparencia apropiada; incluir los visores pertinentes.
4. Seleccionar una pieza/color de una lista NO debe desplazar la página al visor principal. Abrir ventana emergente semitransparente con el modelo completo como contexto y resaltar solo la pieza/zona elegida. Permitir girar/acercar y asignar slot físico. Cerrar conserva cambios, actualiza la cama y mantiene el scroll de la lista. Conservar selección directa por clic geométrico.
5. Laminar, ver capas y acciones del resultado inmediatamente debajo del visor de cama/modelo, antes de listas largas. Mantener funciones del panel derecho y controles coherentes.
6. Mostrar la torre de purga real del resultado multicolor, con posición/recorridos correctos. No usar una torre decorativa. Distinguir ausencia real y filtro oculto; no esconder purgas necesarias por defecto.
7. Medir y mejorar carga lenta de modelos/perfiles. Revisar parsing repetido, catálogo, transferencia, miniaturas de todas las placas y copias de memoria. Caché y carga diferida con invalidación correcta. No eliminar triángulos, colores, negativos ni piezas para aparentar rapidez.
8. AD5X aún no inicia: investigar carga, recepción y arranque en Windows. Registrar fase/endpoint/nombre/tamaño/respuesta sin credenciales. Analizar WinError 10053 y anteriores HTTP 400/E0029; comparar protocolo documentado, no confundir archivo recibido e impresión iniciada. Extender correcciones pertinentes a conectores/futuras unidades. No declarar cierre físico sin evidencia. Pedir solo los registros/pruebas imprescindibles, explicando su finalidad.

## Método y entrega

Recuperar base e instrucciones, revisar capturas y reproducir antes de atribuir causas. Priorizar estados atascados y carga de capas; medir el resultado grande de Starship. Después implementar inspección emergente, cama inferior, acciones cercanas al visor, torre real y rendimiento; corregir transporte por variante documentada. Probar colores físicos, slots vacíos, negativos, placas, pausas, transformaciones, todas las familias y registro de una unidad posterior.

Guardar puntos de recuperación. Entregar instalador Windows x64 completo en dos ZIP, código/pruebas y guía guardados de forma duradera. Informar punto por punto qué se resolvió, cómo se verificó y qué queda pendiente, separando pruebas locales, motor Linux, Windows y hardware. No presentar ajustes tentativos ni contadores de pruebas como garantía de funcionamiento físico.

## Actualización durante el trabajo
El usuario confirmó que el archivo de la AD5X NO aparece en memoria tras el error de la 018. El fallo observado es de transferencia, antes del arranque. Se sustituyó el transporte de carga Flashforge por streaming aiohttp que espera realmente 100-continue, conserva longitud conocida y no solicita impresión durante la carga. El receptor local verifica bytes exactos y ausencia de cuerpo antes de 100; esto no demuestra aún recepción física en la AD5X. Se añadió reintento exclusivamente manual, autorizado tras revisar la máquina, con nombre nuevo y sin reintento automático de inicio.

Existe un punto de recuperación de la 019 en Imaquina_Slicer_Integrado_019_Codigo_y_Pruebas.zip, libfile_62dae540aa80819182574cdc6d62ac6c. Consultar su versión actual y docs/ESTADO_019.json o VALIDACION_019.json para distinguir checkpoint y entrega final. El caso Starship de 285.797.524 bytes de G-code contiene 8.821.152 recorridos y 1.129 capas; se ha representado completo con torre y volumen, sin truncamiento. El búfer GPU directo ocupa 317.561.472 bytes frente a una expansión previa estimada de 3.175.614.720 bytes. En renderizado por software el ensayo completo sigue siendo costoso: no prometer velocidad de Windows sin medirla allí.
