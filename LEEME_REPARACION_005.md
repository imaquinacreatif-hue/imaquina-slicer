# Imaquina Slicer · reparación de sesión 0.0.5

Cierra la ventana que muestra el mensaje de acceso y ejecuta **Imaquina_Slicer_Reparar_Inicio_005.exe** en la misma PC. Al finalizar, pulsa **Abrir Slicer**. No requiere abrir BAT, borrar datos ni reinstalar los componentes grandes.

La recuperación de datos de 0.0.4 se conserva. Esta entrega cambia la entrada al panel: primero carga una página del servidor local que establece la sesión, comprueba mediante una petición autenticada que la cookie ya se acepta y solo entonces abre el panel. Evita depender de la cookie Strict dentro de una cadena de redirecciones iniciada desde el splash nativo. Si la sesión sigue sin aceptarse, muestra un mensaje legible y un reintento acotado, no el JSON que indicaba abrir INICIAR_WINDOWS.bat.

Se conservan HttpOnly y SameSite=Strict, el servicio limitado a la PC local y las validaciones de acceso. No se habilitan rutas de control sin autenticación. El código del Monitor r19 y las conexiones, cámaras y G-code permanecen sin cambios.

El actualizador acepta las huellas verificadas de 0.0.2, 0.0.3/R2 y 0.0.4. La comprobación en la PC incluye sesión, panel, CSS, JavaScript y la interfaz del Monitor con datos aislados. No se conectan impresoras durante esa prueba.

Se verificaron 35 pruebas Python y tres comprobaciones de comportamiento del script de sesión. Son pruebas de servidor HTTP y de lógica JavaScript; no se presentan como ejecución real de WebView2/Windows. El fallo observado en la captura es un rechazo de sesión; la atribución a la redirección inicial es el diagnóstico de código que motiva esta corrección, pendiente de confirmar en la PC.

Referencia: https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie#samesitesamesite-value
