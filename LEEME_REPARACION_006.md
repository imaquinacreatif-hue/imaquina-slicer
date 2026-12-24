# Imaquina Slicer · reparación de interfaz 0.0.6

Cierra la ventana vacía y ejecuta **Imaquina_Slicer_Reparar_Inicio_006.exe** en la misma PC. Al terminar, pulsa **Abrir Slicer**. No requiere reinstalar los componentes grandes ni borrar datos.

El código anterior consultaba la tabla MIME de Windows para servir JavaScript y enviaba X-Content-Type-Options: nosniff. Una asociación de .js con text/plain o application/octet-stream bloquea su ejecución en el navegador: se ven los estilos, pero la interfaz no se inicia. La nueva versión usa tipos explícitos text/javascript y text/css, con UTF-8, independientemente del registro de Windows.

El actualizador incluye también web/index.html y web/app.js, con respaldos de los archivos anteriores. Esos recursos usan un identificador de versión para evitar respuestas antiguas en caché. El HTML vigila el arranque del script y muestra un error si no se confirma. Los errores del cliente se registran localmente en `%LOCALAPPDATA%\ImaquinaSlicer\registros\interfaz-web.json`. No se envían a servicios externos.

La comprobación del reparador exige tipos MIME correctos, además de respuestas y contenido. Se conserva la autenticación Strict/HttpOnly, el cierre de SQLite y las funciones del Monitor r19.

Verificación: 38 pruebas Python, incluidas dos que simulan una asociación MIME incorrecta de Windows. Una prueba adicional ejecuta el HTML y JavaScript reales con un DOM y un servidor HTTP aislado: carga tres impresoras de prueba, navega por todas las secciones, selecciona una impresora, prepara el canvas, abre/cierra el formulario de conexión, guarda la ruta de un laminador y verifica que persiste, conserva el iframe del Monitor y pulsa Actualizar. No usa impresoras físicas ni se presenta como una prueba visual de WebView2. La comprobación de funcionamiento en Windows sigue pendiente en la PC del usuario.

Para reproducir la prueba DOM en desarrollo: instalar la dependencia de tests/package.json y definir LINKEDOM_MODULE con la ruta absoluta a node_modules/linkedom antes de ejecutar unittest. El programa instalado no requiere Node ni linkedom.
