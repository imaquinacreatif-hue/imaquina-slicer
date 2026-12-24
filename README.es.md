[English](README.md) · **Español** · [Français](README.fr.md)

# <img src="assets/alebrije-logo.png" alt="Alebrije" height="46" align="top" /> Alebrije Slicer

**El laminador todo-en-uno para la Snapmaker U1: del archivo descargado a la impresión monitoreada, sin salir del programa.**

![versión](https://img.shields.io/badge/versi%C3%B3n-1.0-2da44e) ![Windows](https://img.shields.io/badge/Windows-0969da) ![Snapmaker U1](https://img.shields.io/badge/Snapmaker%20U1-8250df) ![AGPL-3.0](https://img.shields.io/badge/AGPL--3.0-57606a)

<p align="center">
  <img src="assets/00-intro.gif" alt="Alebrije Slicer" width="820" />
</p>

Alebrije Slicer reúne en una sola aplicación todo el flujo de la impresión 3D multicolor —importar, convertir, colorear, ajustar, laminar, enviar y vigilar— para que no tengas que saltar entre programas, pestañas del navegador o la pantalla de la máquina. Siete ventajas lo resumen:

### Contenido

1. [Un solo programa, cualquier modelo — conversión de perfil automática](#p1)
2. [Hasta tres modelos a la vez — un laminador, tres camas](#p2)
3. [Gestión de colores clara — tus colores reales, o emparejamiento automático](#p3)
4. [Ajustes de la máquina, dentro del mismo programa](#p4)
5. [Módulos de Cámaras y G-code — ver y entender la impresión en marcha](#p5)
6. [Vigilancia por inteligencia artificial](#p6)
7. [Bobinas, inventario y costos en tiempo real](#p7)
- [Requisitos del sistema](#requisitos)

---

<a id="p1"></a>

## 1. Un solo programa, cualquier modelo — conversión de perfil automática

Módulo: ![Módulo: Slicer](https://img.shields.io/badge/M%C3%B3dulo-Slicer-11182a?style=flat-square)

Descarga el modelo que quieras, de donde quieras —un repositorio de modelos, un marketplace o el archivo que te pasó alguien— y ábrelo directamente. Alebrije Slicer reconoce el formato (STL, 3MF, OBJ, incluso proyectos que ya vienen pintados) y **genera por sí solo el perfil correcto para la Snapmaker U1**: boquillas, cama, velocidades y temperaturas listas desde el primer segundo.

Se acabaron los puentes de conversión, los perfiles que hay que importar a mano y abrir un segundo programa solo para «traducir» el archivo. Mientras otros flujos de trabajo te obligan a encadenar herramientas y a adivinar qué ajuste corresponde a tu máquina, aquí **abres y listo**: el modelo llega a la cama con el perfil oficial ya aplicado.

<p align="center">
  <img src="assets/01-importar.gif" alt="Del modelo descargado de MakerWorld al laminado, sin salir del programa — proceso real, acelerado." width="820" />
  <br /><sub><em>Del modelo descargado de MakerWorld al laminado, sin salir del programa — proceso real, acelerado.</em></sub>
</p>

---

<a id="p2"></a>

## 2. Hasta tres modelos a la vez — un laminador, tres camas

Módulo: ![Módulo: Slicer](https://img.shields.io/badge/M%C3%B3dulo-Slicer-11182a?style=flat-square)

Trabaja con **hasta tres modelos distintos al mismo tiempo**, cada uno en su propia cama, con sus posiciones, copias, colores y laminado independientes. Y cada modelo puede contener **varias placas de modelado** —en el ejemplo, un cohete repartido en seis placas (casco, motores, aletas, soportes…)— organizadas sin perder de vista el conjunto.

Mientras una cama se está imprimiendo, Alebrije Slicer **protege tu trabajo**: no te deja enviar por error la impresión de otra placa a esa misma máquina mientras está ocupada. Pero sí puedes abrir y revisar el modelo **ya laminado** de las otras camas para saber de antemano **cuánto filamento consumirá y cuánto tardará**, y dejarlo listo para enviarlo en cuanto la impresora quede libre.

Cambias entre camas con un clic y nunca pierdes el trabajo de una por tocar otra — la diferencia entre un escritorio ordenado con tres proyectos abiertos y tener que cerrar uno para empezar otro.

> Aclaración: estas «camas» no son las bandejas de un solo archivo, sino tres espacios de trabajo completos conviviendo en el mismo laminador.

<p align="center">
  <img src="assets/02-camas.gif" alt="Cambio entre camas con los modelos ya laminados — proceso real, acelerado." width="820" />
  <br /><sub><em>Cambio entre camas con los modelos ya laminados — proceso real, acelerado.</em></sub>
</p>

<p align="center">
  <img src="assets/02-placas-camas.png" alt="Barra de camas: Cama 1 (Jaguar) imprimiendo + Cama 2 (Starship, 6 placas) — 2 de 3 en uso." width="820" />
  <br /><sub><em>Barra de camas: Cama 1 (Jaguar) imprimiendo + Cama 2 (Starship, 6 placas) — 2 de 3 en uso.</em></sub>
</p>

<p align="center">
  <img src="assets/02-tres-camas.png" alt="Cada impresora admite hasta 3 camas; aquí cargando un modelo en la segunda." width="820" />
  <br /><sub><em>Cada impresora admite hasta 3 camas; aquí cargando un modelo en la segunda.</em></sub>
</p>

---

<a id="p3"></a>

## 3. Gestión de colores clara — tus colores reales, o emparejamiento automático

Módulo: ![Módulo: Slicer](https://img.shields.io/badge/M%C3%B3dulo-Slicer-11182a?style=flat-square)

Los colores que ves en pantalla son los colores reales que tienes montados en la impresora. Alebrije Slicer **lee la paleta cargada en cada slot** y te deja asignar cada zona del modelo al color que de verdad tienes puesto —o dejar que el programa haga el **emparejamiento automático al color más parecido** de los registrados.

Cada pieza y cada zona pintada se identifican por separado: seleccionas una zona, se resalta y la mandas al slot que quieras (T1, T2, T3…). Si el modelo ya venía pintado, Alebrije respeta esas zonas de origen y solo te pide decidir a qué material real van. Donde otras soluciones te hacen cuadrar colores a ciegas y cruzar los dedos para que coincidan con la bobina, aquí **lo que diseñas es exactamente lo que sale de la máquina**.

**Mezclas de color:** ¿necesitas un color que no tienes en bobina? Alebrije Slicer crea una **mezcla** a partir de dos o más filamentos reales —por ejemplo «60 % T1 + 40 % T2»— que la impresora alterna capa a capa, y la ofrece como **un color más** que puedes asignar a cualquier pieza —o a cualquier zona pintada— del modelo. Se lamina con el motor real de Snapmaker Orca, y la pestaña **Resultado** te dice de antemano **cuántos cambios de cabezal** hará la impresión, para que sepas lo que implica.

<p align="center">
  <img src="assets/03-colores.gif" alt="Gestión de colores en acción — pintar por zonas y asignar slots, con el laminado acelerado (proceso real)." width="820" />
  <br /><sub><em>Gestión de colores en acción — pintar por zonas y asignar slots, con el laminado acelerado (proceso real).</em></sub>
</p>

<p align="center">
  <img src="assets/03b-mezclas.gif" alt="Mezclas de color: un color nuevo hecho de varios filamentos reales, aplicado a la pieza — se lamina con el motor de Snapmaker Orca." width="820" />
  <br /><sub><em>Mezclas de color: un color nuevo hecho de varios filamentos reales, aplicado a la pieza — se lamina con el motor de Snapmaker Orca.</em></sub>
</p>

<p align="center">
  <img src="assets/03-colores-pantalla.png" alt="Pantalla de colores del modelo: pinta por áreas, cambia el color por slot o usa los colores más parecidos." width="820" />
  <br /><sub><em>Pantalla de colores del modelo: pinta por áreas, cambia el color por slot o usa los colores más parecidos.</em></sub>
</p>

<p align="center">
  <img src="assets/03-colores-asignacion.png" alt="Cada color de origen del modelo se asigna a un slot real de la impresora, zona por zona." width="820" />
  <br /><sub><em>Cada color de origen del modelo se asigna a un slot real de la impresora, zona por zona.</em></sub>
</p>

---

<a id="p4"></a>

## 4. Ajustes de la máquina, dentro del mismo programa

Módulo: ![Módulo: Printers](https://img.shields.io/badge/M%C3%B3dulo-Printers-11182a?style=flat-square)

Temperaturas de boquilla y cama, velocidad de los ventiladores, ritmo de impresión… todo se ajusta **desde el módulo Impresoras de Alebrije Slicer**. No hace falta abrir Fluidd en el navegador ni toquetear la pantalla de la impresora: pulsas el valor objetivo, lo editas y la máquina obedece, con los valores reales a la vista (actual / objetivo y el estado de calentamiento por color).

Así afinas sobre la marcha lo que el material o la pieza vayan pidiendo —subir un ventilador, bajar una temperatura— sin salir del programa donde laminas y vigilas. Es tener el panel de control de la impresora integrado, en vez de repartido entre tres interfaces distintas.

<p align="center">
  <img src="assets/04-ajustes-vivo.png" alt="Módulo Impresoras: edita temperaturas (actual/objetivo) y la velocidad de cada ventilador en vivo." width="820" />
  <br /><sub><em>Módulo Impresoras: edita temperaturas (actual/objetivo) y la velocidad de cada ventilador en vivo.</em></sub>
</p>

<p align="center">
  <img src="assets/04-ajustes-perfil.png" alt="Y para dejarlo fijo, los ajustes del perfil de impresión se guardan desde el propio laminador." width="820" />
  <br /><sub><em>Y para dejarlo fijo, los ajustes del perfil de impresión se guardan desde el propio laminador.</em></sub>
</p>

---

<a id="p5"></a>

## 5. Módulos de Cámaras y G-code — ver y entender la impresión en marcha

Módulo: ![Módulo: Cameras](https://img.shields.io/badge/M%C3%B3dulo-Cameras-11182a?style=flat-square) ![Módulo: G-code](https://img.shields.io/badge/M%C3%B3dulo-G--code-11182a?style=flat-square)

**Módulo de Cámaras:** la vista en vivo de lo que ocurre en la cama, con grabación y timelapse, para que veas la impresión de verdad sin levantarte, junto a las estadísticas y temperaturas del trabajo en curso.

**Módulo de G-code:** una simulación del recorrido que va **en sincronía con la impresora**, capa por capa (por ejemplo «capa 82/245»), con los colores reales del G-code, las temperaturas actuales de cada cabezal y el avance reportado por la máquina. Así comparas lo que *debería* estar haciendo con lo que la cámara muestra que *hace*.

Juntos te dan algo que normalmente queda repartido entre la pantalla de la máquina y una app aparte: **ver y entender la impresión desde el mismo lugar donde la preparaste**.

<p align="center">
  <img src="assets/05-gcode.png" alt="Módulo G-code: la simulación avanza en sincronía con la impresora, capa 82/245, con temperaturas reales de cada cabezal." width="820" />
  <br /><sub><em>Módulo G-code: la simulación avanza en sincronía con la impresora, capa 82/245, con temperaturas reales de cada cabezal.</em></sub>
</p>

<p align="center">
  <img src="assets/05-camara.png" alt="Cámara en vivo del trabajo en curso, con tiempos, velocidad, slot y consumo estimado." width="820" />
  <br /><sub><em>Cámara en vivo del trabajo en curso, con tiempos, velocidad, slot y consumo estimado.</em></sub>
</p>

---

<a id="p6"></a>

## 6. Vigilancia por inteligencia artificial

Módulo: ![Módulo: Cameras](https://img.shields.io/badge/M%C3%B3dulo-Cameras-11182a?style=flat-square)

> ⚠️ **En desarrollo** — todavía no podemos asegurar ni garantizar que funcione al 100 %.

Alebrije Slicer incorpora un sistema de **vigilancia por inteligencia artificial** que observa la cámara durante la impresión para detectar fallas —spaghetti, despegues de la cama, atascos— y avisarte antes de que una impresión fallida arruine horas de trabajo y material.

Durante la configuración, el asistente te guía para calibrar la cámara (encuadre de la cama, puntos de referencia) de modo que la IA tenga una buena base desde la cual vigilar. Es una capa de tranquilidad pensada para las impresiones largas y desatendidas. Seguimos puliendo su precisión; por eso la presentamos como una función en evolución y no como una promesa cerrada.

<p align="center">
  <img src="assets/06-ia.png" alt="Configuración de la vigilancia por IA durante el alta de la impresora." width="820" />
  <br /><sub><em>Configuración de la vigilancia por IA durante el alta de la impresora.</em></sub>
</p>

<p align="center">
  <img src="assets/06-calibracion.png" alt="Calibración de la cámara real para dar a la IA una buena referencia de la cama." width="820" />
  <br /><sub><em>Calibración de la cámara real para dar a la IA una buena referencia de la cama.</em></sub>
</p>

---

<a id="p7"></a>

## 7. Bobinas, inventario y costos en tiempo real

Módulo: ![Módulo: Spools](https://img.shields.io/badge/M%C3%B3dulo-Spools-11182a?style=flat-square) ![Módulo: Costs](https://img.shields.io/badge/M%C3%B3dulo-Costs-11182a?style=flat-square)

Alebrije Slicer lleva la cuenta de **cuánto filamento te queda en cada bobina**, dónde está montada y en qué se ha usado: peso restante, porcentaje, valor del inventario y precio por bobina. Nada de adivinar si llegas al final de la pieza.

Y mientras imprimes, el módulo de **Costos calcula en tiempo real** lo que lleva gastado ese trabajo —filamento, desgaste, electricidad, mantenimiento— y lo que la máquina ha gastado en el mes. Sabes el costo real de cada pieza, no una estimación de servilleta.

> 🔔 En proceso: un módulo de **notificaciones** para avisarte de bobinas bajas, fin de impresión y alertas de la vigilancia.

Pocas herramientas del sector cruzan el laminado con el inventario y la contabilidad; aquí el *negocio* de imprimir —qué tienes, qué gastas, cuánto cuesta— vive en el mismo programa que la impresión.

<p align="center">
  <img src="assets/07-bobinas.png" alt="Módulo Bobinas: filamento restante por slot, peso, porcentaje y valor del inventario." width="820" />
  <br /><sub><em>Módulo Bobinas: filamento restante por slot, peso, porcentaje y valor del inventario.</em></sub>
</p>

<p align="center">
  <img src="assets/07-costos.png" alt="Módulo Costos: gasto en vivo de la impresión en curso y del mes." width="820" />
  <br /><sub><em>Módulo Costos: gasto en vivo de la impresión en curso y del mes.</em></sub>
</p>

---

<a id="requisitos"></a>

## 💻 Requisitos del sistema

| | Mínimo | Recomendado |
|---|---|---|
| **Sistema** | Windows 10 (64 bits) | Windows 11 (64 bits) |
| **Procesador** | x64 de 2 núcleos | x64 de 4 núcleos o más (lamina más rápido) |
| **Memoria (RAM)** | 4 GB | 8 GB o más |
| **Gráficos** | Compatible con OpenGL 3.3 (vista 3D) | Tarjeta dedicada |
| **Espacio en disco** | ~2 GB libres | — |
| **Descarga** | Instalador de ~0,95 GB (todo incluido, sin conexión) | — |
| **Conexión** | Red local (Wi-Fi o Ethernet) para la Snapmaker U1 | — |

### 📦 Qué instala en tu PC

El instalador es **todo en uno y funciona sin conexión**: no necesitas descargar nada más. Para que sepas exactamente qué prepara en tu equipo:

**Solo si tu PC aún no los tiene** (componentes de Windows, a nivel de sistema):
- **Microsoft Edge WebView2 Runtime** — el motor que muestra la interfaz.
- **.NET Framework 4.8**
- **Visual C++ Redistributable (x64)**

**Siempre, pero de forma aislada para Alebrije Slicer** (sin tocar tus otros programas ni otras versiones que ya tengas):
- **Python 3.13**, en una carpeta propia de la aplicación (no modifica el PATH de Windows ni ninguna otra instalación de Python que tengas).
- Las **librerías** que usa para la vigilancia (visión por computadora y video).
- El **motor de laminado** (Snapmaker Orca) y el **modelo de inteligencia artificial** de vigilancia.

> ℹ️ Si es la primera vez que tu PC instala **.NET**, Windows puede pedirte reiniciar. Vuelve a ejecutar el instalador después y continuará.

### ▶️ Primer arranque — «Windows protegió tu PC»

La primera vez que ejecutes el instalador, Windows puede mostrar una pantalla azul **«Windows protegió tu PC»**. Es normal: aparece porque el instalador aún no tiene firma digital, **no porque sea peligroso**. Para continuar:

1. Haz clic en **Más información**.
2. Pulsa **Ejecutar de todas formas**.
3. Acepta el aviso de **Control de cuentas de usuario (UAC)** y la instalación continúa.

<p align="center">
  <img src="assets/smartscreen.png" alt="Cómo pasar el aviso de Windows SmartScreen: Más información, luego Ejecutar de todas formas, luego aceptar UAC." width="820" />
</p>

> Solo lo verás en el primer arranque. Si tu antivirus también marca un editor desconocido, permite Alebrije Slicer de la misma forma.

---

<p align="center"><sub>Alebrije Slicer · Snapmaker U1 · Windows · AGPL-3.0</sub></p>
