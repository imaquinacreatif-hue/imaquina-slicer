# Imaquina Slicer · reparación 0.0.4

Ejecuta **Imaquina_Slicer_Reparar_Inicio_004.exe** en la misma PC. Admite las copias verificadas de 0.0.2 y 0.0.3. Al terminar, pulsa **Abrir Slicer**. No requiere reinstalar los componentes grandes.

Corrige el error WinError 32 al mover `importacion-003.pending/taller.sqlite3` a la ubicación activa. El código anterior usaba la conexión SQLite como gestor de contexto: eso cierra la transacción pero no la conexión. Las dos conexiones continuaban abiertas al intentar mover el archivo. Ahora se cierran explícitamente, incluso cuando falla la copia o la comprobación. También se cierra explícitamente la conexión auxiliar de la prueba de instalación.

Se conserva la recuperación de carpetas pendientes y el respaldo explícito del archivo de activación de la revisión R2. El actualizador reconoce tanto los archivos de 0.0.2 como los de 0.0.3/R2 y los respalda antes de aplicar cambios. El Monitor r19, las cámaras, el G-code y los controles no se modifican.

Se verificaron 31 pruebas Python. Tres pruebas específicas usan conexiones SQLite reales y una restricción de renombrado que modela el bloqueo de Windows: la función anterior falla con ambas conexiones abiertas; la nueva cierra ambas antes de mover, conserva los registros y libera conexiones también al fallar. No se presenta esa simulación como ejecución real de Windows. El reparador comprueba el backend con datos aislados en la PC antes de activar la versión.

No borres bases de datos ni carpetas de importación. Las copias incompletas se conservan en `recuperacion_importaciones` y el Monitor original permanece intacto.

Referencia del comportamiento del gestor de contexto de SQLite: https://docs.python.org/3.13/library/sqlite3.html#how-to-use-the-connection-context-manager
