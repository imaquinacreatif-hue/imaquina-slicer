# Reparador 0.0.3 · revisión R2

Ejecuta `Imaquina_Slicer_Reparar_Inicio_003_R2.exe` en la misma PC. Reintenta la actualización desde 0.0.2 y conserva la recuperación de inicio 0.0.3. No requiere las dos partes grandes ni reinstalar el programa completo.

Esta revisión corrige el fallo de activación `Replace con los argumentos 3: La ruta de acceso no tiene un formato válido`. La llamada anterior pasaba `$null` como tercer argumento; ahora se construye y valida una ruta absoluta para el respaldo. Se comprueba el contenido de `current.json` antes de confirmar la actualización y se restaura su copia anterior si el paso falla.

Se conservan los archivos anteriores de la aplicación y no se borran datos del Monitor ni de Slicer. El actualizador cierra únicamente el proceso de escritorio del Slicer instalado. Al terminar, pulsa **Abrir Slicer**.

El código de la aplicación y su recuperación es idéntico al de 0.0.3; cambió el actualizador. Se verificaron sus argumentos, la sintaxis de PowerShell y el contenido y las huellas de los archivos distribuidos. No se ejecutó Windows en este entorno; el propio reparador comprueba el backend con datos aislados antes de activar la versión.
