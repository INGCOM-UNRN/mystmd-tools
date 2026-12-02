# Changelog

Todos los cambios notables de este proyecto se documentan en este archivo.
Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/);
versiones según [SemVer](https://semver.org/lang/es/).

## [2027-A.0] - 2026-12-02

### Agregado

- **plugins**: agregar plugin dibu-myst y pruebas (`3964ba9`)
- **snippets**: soporte para compilacion y validacion de firmware con hardboiled build (Ola 29) (`48efeb1`)
- **catalog**: agregar check-catalog-links para validar referencias a reglas 0xXXXXh y satélites (`1390bb7`)
- **a11y**: fallar ante tablas sin cabecera semántica y enlaces vacíos en check-a11y (`5c70f80`)
- **calidad**: enlaces externos caídos con --externos y bloques de código sin lenguaje (QoL #709, #713) (`09a1b98`)
- **check-a11y**: auditoría de accesibilidad del material MyST (revisión 05 §3) (`8c61f93`)

### Cambiado

- **cli**: tomar el contrato de línea de comandos y los textos en español de yutani (N-ECO-14) (`2e8047a`)

### Corregido

- **mensajes**: unificar términos con el apunte en los textos docentes (Ola 43) (`0300128`)
- **snippets**: no dar por inválidos los fragmentos didácticos de C (N-MYST-02) (`09f1684`)

### Documentación

- **readme**: sincronizar referencia generada de comandos (`706f886`)
- **readme**: actualizar información de contacto (`5462d70`)
- moodle-toolbox ahora se llama voight (`65d863c`)
- **readme**: códigos de salida y salida JSON en la referencia generada (N-ECO-09) (`91a227d`)
- **manual**: instalar desde git y no desde la ruta local del docente (N-ECO-21) (`26a33c1`)
- **readme**: referencia generada de requisitos por sistema y comandos (N-ECO-09) (`3e0f6e1`)

### Mantenimiento

- **workflows**: actualizar actions a versiones con Node.js 24 (`88762bb`)
- **deps**: actualizar pin de yutani a 6e42d7ab (`7d1443e`)
- **deps**: apuntar yutani y URLs del proyecto a INGCOM-UNRN (`78d43fb`)
- **deps**: subir yutani a 6f95ad9 (yutani.ia) (`1e7c3fd`)
- **mypy**: tipos del paquete sin errores y exigidos en el CI (`04f1c0c`)
- **ruff**: reglas B (bugbear, sin B008) corregidas y exigidas en el CI (`55d3107`)
- **deps**: sube yutani a cf49348 (problemas de YAML en español) y alinea fijaciones (`ce71649`)
- **deps**: subir yutani a 31f79c9 (taxonomía común de hallazgos) (`bc63da9`)
- **pyproject**: apuntar las URLs al repositorio real (N-ECO-11) (`230d77d`)
- **deps**: subir yutani a 4b99a42 (N-ECO-14) (`e70deec`)

## [0.3.0] - 2026-09-28

Primera versión con registro de cambios; lo anterior está en el historial de git.

### Agregado

- **cli**: cumplir el contrato de línea de comandos de LINEAMIENTOS §3.2 (N-ECO-04) (`f919a0f`)

### Corregido

- **cli**: recorrer los directorios recibidos y fallar si no hay archivos Markdown (N-MYST-01) (`096b108`)

### Documentación

- agregar el texto de la licencia GPL-3.0-or-later que declara pyproject (N-ECO-06) (`976bb42`)
- incorporar manual de uso integral y referencia tecnica (myst-tools) (`a55f7db`)

### Mantenimiento

- **calidad**: verificar errores de Python y dependencias vulnerables (N-ECO-08, N-ECO-13) (`319329a`)
- **deps**: mover las dependencias de desarrollo a dependency-groups (N-ECO-07) (`b28fd15`)
