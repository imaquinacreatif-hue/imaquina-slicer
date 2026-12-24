# Reparación de inicio · Imaquina Slicer 0.0.3

Ejecuta **Imaquina_Slicer_Reparar_Inicio_003.exe** en la PC donde instalaste 0.0.2. No hace falta descargar otra vez las dos partes grandes. La actualización cierra únicamente el proceso de escritorio del Slicer instalado, respalda sus archivos, aplica la reparación y comprueba el backend con una base de prueba aislada. Al terminar, pulsa **Abrir Slicer**.

No borres manualmente `importacion.pending` ni los datos del Monitor. La nueva recuperación conserva las carpetas incompletas en `%LOCALAPPDATA%\ImaquinaSlicer\recuperacion_importaciones`. Si ya existe una base local válida, se mantiene; si falta, se recupera desde el Monitor original.

El inicio muestra etapa, tiempo y bytes copiados. Las grabaciones y cachés históricas permanecen en el Monitor original para no bloquear la apertura. Los modelos activos y las referencias de calibración de cámara se copian. El original no se modifica y el código del Monitor r19 permanece intacto.

La recuperación tiene un límite de 45 segundos y el inicio completo de 90 segundos. Si se supera un límite, aparece un error con acceso a los registros en lugar de una animación indefinida. Estos límites son medidas de control, no tiempos garantizados de funcionamiento en tu PC.

El error `Hay una importación incompleta` de 0.0.2 fue reproducido con una copia pendiente de prueba. La recuperación, retención del original, bloqueo de SQLite y límites de espera se verificaron en pruebas controladas. La ejecución de la actualización y la ventana en Windows siguen pendientes de validar en la PC del usuario; no se afirma que la captura pruebe otras causas de bloqueo.
