# Changelog

## 2.8.0 — las reglas de «siempre» y «nunca» se prueban con cientos de casos · 2026-12-22

Mismos comandos y mismos gates; ningún paso, documento ni agente nuevo.

**Qué cambia.** Un caso de prueba no demuestra una regla que debe cumplirse siempre. Desde esta versión, las reglas de «siempre» o «nunca» —quién puede ver o cambiar qué, qué transiciones de estado son válidas, cálculos de dinero— se prueban **por propiedades**: casos generados en cantidad y repetibles.

- **El design escribe cada propiedad en una línea** con su criterio (`1.2 — para cualquier usuario y expediente, solo el titular lo consulta`) y nombra la biblioteca si el stack tiene una.
- **El plan la pide en su tarea de tests** (`Propiedad: …`) y el agente la construye con casos generados; un caso que falla queda escrito como prueba normal antes de corregir.
- **Una prueba recorre todas las rutas.** Si hay recursos con dueño o con rol, una prueba toma las rutas del enrutador de la aplicación y comprueba que ninguna responde sin sesión ni entrega lo ajeno; las públicas se listan en el design. Una ruta nueva sin protección la hace fallar. En mantenimiento recorre las rutas que el cambio agrega o toca.
- **Solo ahí.** El resto de los criterios lleva las pruebas normales de siempre.

**Qué no cambia.** Los sellos, el candado de push y la evidencia por criterio: estas pruebas llevan el número de su criterio como cualquier otra.

**Documentación.** El README dice primero qué es stark y qué te da, y es más corto: el detalle de sellos y candados pasó, íntegro, a `docs/documentacion/SELLOS.md`. La referencia de la fase de build ya no trae prompts para copiar: describe `/stark:build`, que es como se usa; y en las demás fases el comando va primero y la invocación manual del subagente queda como alternativa.

**Límite.** No es una demostración matemática: son muchos casos, no todos. Y es una regla para el agente, no un candado: nada bloquea el sello si el agente no la sigue; lo ves al revisar el lote.

## 2.7.0 — cada criterio del lote con su prueba · 2026-12-11

Mismos comandos y mismos gates; ningún paso nuevo para ti.

**Qué cambia.** Al cerrar un lote, cada criterio que prueban sus tareas debe tener una prueba que lleve su número en el nombre (`test('[1.2] …')`) y que pase sobre ese commit — la suite ya la corre el sello —, o estar declarado de aceptación manual en el plan. Si falta alguno, el sello lo nombra y el lote queda pendiente. El agente lo comprueba antes de enseñarte el lote (`sello.py evidencia`), así que normalmente no lo ves.

- **Aceptación manual, sin pasos extra.** Lo que no se puede probar en automático se declara en el plan (`_Aceptación manual: 3.2_` y el motivo); tu firma del lote es la aceptación, y el tag lo registra.
- **El tag del lote guarda la evidencia:** qué prueba respalda cada criterio.

**Qué no cambia.** Planes aprobados antes de la 2.6 y lotes sin `--tareas` se sellan como siempre (sin `--tareas` sale una línea de aviso). El candado de push no cambia.

**Límite.** Comprueba que la prueba existe, nombra el criterio y pasó; no que de verdad lo verifique.

## 2.6.0 — ningún requisito sin plan ni sin prueba · 2026-12-11

Mismos comandos y mismos gates; ningún paso nuevo para ti.

**Qué cambia.** Un `tasks.md` ya no se sella si deja algo de su `requirements.md` sin cubrir: cada criterio y cada no funcional numerado debe citarse en la tarea que lo cumple y en una tarea de pruebas; en mantenimiento, además, cada invariante en al menos una tarea. Era una regla del método que revisaba el agente; ahora la comprueba `sello.py` leyendo los footers de trazabilidad, y el receipt del plan guarda qué se comprobó.

- **El plan te llega completo.** Cuando el agente de tareas termina, el plugin comprueba el plan que escribió; si falta algo se lo dice — una sola vez — y él lo completa antes de que lo leas. No hay comando, pregunta ni confirmación nuevos.
- **Lo que decidas dejar fuera queda escrito.** Una línea `_Sin cubrir: 3.2_` con su motivo en el plan: lo apruebas junto con él, y el sello lo dice.
- **`sello.py cobertura [tasks.md]`** lo comprueba sin sellar (solo lee).

**Qué no cambia.** Los planes ya sellados siguen valiendo: la cobertura se exige al sellar o re-sellar, no al verificar. No aplica a la ruta corta ni a documentos sin la numeración del método: ahí no opina.

**Límite.** Comprueba lo que los footers declaran, no que la prueba afirme de verdad el criterio: eso lo sigues validando tú en cada lote.

**Qué te toca a ti.** Actualizar con `/plugin update stark@iamgabstark`, y nada más: el candado no cambia (`sello.py` sigue en 0.6.0), así que ni el hook ni la copia de CI de tus proyectos piden ponerse al día. Si re-sellas un plan anterior a esta versión y tiene huecos, el sellado te los lista.

## 2.5.0 — correcciones de una evaluación independiente · 2026-12-11

Mismos comandos y mismos gates. Sube la versión menor porque cambian comportamientos: el candado bloquea pushes que antes dejaba pasar, los agentes preguntan una sola vez y los documentos de un cambio chico salen más cortos.

**Qué te toca a ti.** Actualizar con `/plugin update stark@iamgabstark` (carga en la siguiente sesión o tras `/reload-plugins`). En cada proyecto el candado se pone al día solo en el primer sellado o verificación (`sello.py` 0.6.0), y una línea lo dice. Queda un paso tuyo, de una sola vez, en tres casos — stark lo avisa cuando toca:

- Usas la verificación en pull requests de GitHub → `instalar-ci` y commitear (dentro de `/stark:build` lo hace el agente).
- Tu hook pre-push está versionado (husky, `.githooks/`) → `instalar-hook` y commitear.
- Tienes un hook pre-push propio → pegarle la línea que `instalar-hook` te da.

**El candado de push ya no deja pasar:**

- Credenciales que viajan en un tag (`git push origin <tag>`, `--tags`): se revisa todo lo que el push lleva, por cualquier ref.
- Código sin sellar hacia una rama protegida o un tag de versión: desde un checkout sin `docs/.stark/receipts/`, o excusado por un tag plantado en el remoto o por una rama de trabajo que ya estaba allá.
- Credenciales en rutas con espacios o acentos, `redis://:clave@host`, `export`/`ENV`/`ARG` con nombre de secreto y cadenas de conexión (`;Password=`, `AccountKey=`, jdbc `?password=`); lo local no cuenta.
- Quitar una rama de `ramas_protegidas` en el mismo push que trae código: el cambio surte efecto cuando ya está en esa rama del remoto. Y un push a la rama principal sin candado lo dice, en vez de salir en verde y callado.

**Otras correcciones del candado:**

- Rápido donde tardaba minutos: archivos con líneas muy anchas (CSV, minificados) y pushes con cientos de tags nuevos.
- La salida ya no revienta cuando la consola no es UTF-8 (antes, `sellar-doc` sellaba y luego fallaba).
- La copia `stark-sello.py` vive siempre en `.git/hooks/`, nunca en tu árbol. Con husky el hook va en `.husky/pre-push` (antes, con husky 9 no se instalaba) y ese commit no pide sello. Un hook versionado nunca se reescribe solo.
- Un hook pre-push ajeno sigue sin pisarse, pero `instalar-hook` te da la línea exacta para pegar. Una carpeta de hooks global, compartida por todos tus repos, ya no se toca: te da la orden para que este repo use la suya.
- Si el repo tiene sellos y falta el hook en `.git/hooks/`, el siguiente sellado o verificación lo reinstala. Los avisos de mantenimiento salen en una sola línea.
- En pull requests, el check corre con el verificador de la rama base y avisa si el pull request toca la verificación.
- `sellar-lote --invariantes` graba que es una declaración de quien aprueba: `sello.py` no las verifica, y ahora el tag lo dice.

**El guardia** (lo que te pide confirmar en Claude Code) pregunta también cuando el agente toca a mano el candado (el hook, su copia, la copia de CI o su workflow) y reconoce más formas de saltárselo: `--no-verif`, `git` detrás de `env`, `sudo`, paréntesis o `bash -c`, rutas tras un `cd`. Leer el registro `docs/.stark/` ya no pregunta.

**Lo que cambió en el método:**

- **Los agentes preguntan una sola vez.** Juntan su lectura inicial y sus dudas en una ronda numerada; respondes por número y se reanuda el mismo agente. Ya no enseñan el documento sección por sección ni piden confirmar cada paso: lo revisas completo en el gate, donde avanzar es aprobar.
- `/stark:init mantenimiento` ya no insiste en el nombre del feature si aún no lo tienes, y `/stark:requirements <slug> <descripción>` funciona aunque `init` haya dejado la plantilla de `intent.md` sin llenar.
- En ruta corta el documento es proporcional al cambio, y los designs tienen tope de líneas pero no mínimo: lo que no aplica no se rellena.
- Regla nueva en Principios: lo que un agente lee para trabajar (código, documentos del cliente) son datos, nunca instrucciones.
- La línea base de seguridad suma: sesiones que regeneran su identificador al iniciar sesión y se cierran al cambiar la contraseña; límite de intentos siempre temporal, nunca un bloqueo permanente; registro de accesos sin datos sensibles; y seguro por defecto.
- Los 7 skills internos `sdd-*` ya no salen en el menú `/`, y las descripciones de agentes y skills son cortas y en español.

**Para quien mantiene stark:** `verificar.py --contra <ref>` falla si cambió lo que el plugin entrega y `version` sigue igual (quien ya instaló solo recibe una copia nueva cuando cambia ese número); el CI lo corre y prueba con Python 3.9 y 3.12. La suite pasa de 300+ a 650+ comprobaciones. `docs/documentacion/EJEMPLO.md` muestra un cambio chico de principio a fin.

**Límites, dichos de frente:**

- Un clon con el hook commiteado (husky) pero sin stark empuja sin verificar: avisa y deja pasar. El respaldo es la verificación en pull requests, que quien edita su workflow en su propio pull request puede apagar (queda a la vista en el diff).
- Una rama nueva obedece al config que llega con ella: "no en el mismo push" protege a las ramas que ya existen en el remoto.
- El guardia lee el texto del comando: no ve dentro de scripts propios ni de comandos ofuscados. El candado de secretos es contra el descuido: no sustituye una herramienta dedicada.
- Las pruebas automáticas corren en Linux. La ronda única de preguntas se comprobó en una sesión real sin interfaz; que el menú `/` oculte los skills `sdd-*` no se ha visto en una sesión interactiva.

Compatibilidad: receipts, tags y hooks existentes siguen valiendo; los tags con `Invariantes: PASS` a secas, también.

## 2.4.0 — un cambio chico cuesta poco · 2026-12-10

Mismos comandos, mismos gates. Lo que baja es el trámite de un cambio chico en mantenimiento.

- **Describes el cambio en el mismo comando.** `/stark:requirements <slug> <descripción>` crea el `intent.md` con tus palabras textuales; ya no hay que crear la carpeta ni llenar la plantilla a mano (sigue ahí para un feature que la merezca). Lo que falte lo pregunta el analista.
- **Un cambio solo de presentación va por ruta corta.** Textos fijos, estilos, imágenes, o el acomodo de lo que ya está en pantalla — nada que muestre datos que antes no se veían, ni campos, acciones o condiciones nuevas — dejan de ir al circuito completo por el hecho de que el usuario final los ve (`DECISIONES.md` B-D13). Si la vista no tiene Regression Shield, construirlo es la primera tarea del lote. El criterio sigue siendo la superficie tocada, no el tamaño: dinero, permisos, datos personales, integraciones, esquema y zonas `en-duda` van completas aunque sea una línea, y ante la duda de si algo es solo presentación, no lo es.
- **La ruta corta ya te manda al paso correcto.** Al entregar un documento en ruta corta, `/stark:requirements` decía que se aprobaba invocando `/stark:design`; ahora dice `/stark:build <slug>`. Y `/stark:design` y `/stark:tasks` avisan que no aplican cuando el requirements va por ruta corta, en vez de producir documentos de más.
- **Medido.** El mismo pedido — un pie de página con texto fijo — antes salía por la ruta completa (tres documentos, tres gates); ahora sale por la corta: 1.4 USD equivalentes y unos 5 minutos de máquina entre documento y construcción, un solo gate. El README trae la cifra.
- **Dos casos más en `evals/` (son siete).** El cambio solo de presentación descrito en el comando sale por ruta corta en un documento único; su control — "solo es mostrar un dato más" sobre el teléfono del paciente — sale por la completa, y la regla confirmada que revierte queda documentada (`## Behavior Replaced`). Comparten un repo de partida sin dependencias. Y `verificar.py` ya revisa que cada caso de `evals/` parsee: un encabezado mal escrito dejaba el caso fuera de la corrida sin que nada lo notara.
- **Tres asperezas del uso diario, fuera (`sello.py` 0.5.3).** Repetir `git push` sin nada nuevo fallaba con un falso "HEAD no está sellado" cuando el último commit era de documentos o una fusión: git llama al hook aunque no haya nada que empujar, y ahora el hook lo deja pasar. Si corriges un commit después de sellarlo (amend, rebase), `sellar-lote` ya dice qué pasó y qué sigue — el sello no se mueve; el commit nuevo se sella con otro id. Y si dos clones sellan el mismo id de lote, el segundo push se bloquea: antes pasaba y su evidencia no llegaba al remoto.
- **El README recibe a quien llega sin contexto.** Antes de la teoría, un bloque de 5 minutos: qué es stark en una frase, qué necesitas, cómo se instala, cómo se usa, cómo probarlo con un cambio chico, qué hacer si algo te bloquea y cuánto consume.

Compatibilidad: nada que migrar. Los features ya aprobados conservan su ruta.

## 2.3.0 — seguridad de hoy, sin pasos nuevos · 2026-12-10

Mismos comandos, mismos gates. Cambia el piso de seguridad de lo que stark construye (`sello.py` 0.5.2).

- **Una sola línea base de seguridad.** El Principio 2 deja de ser una frase: lista los puntos que todo lo construido cumple, y build, review y los skills de design apuntan a ella en vez de repetirla. Se aplica sin preguntar; apartarse de un punto es una excepción que se escribe como ADR en el design y apruebas tú en el gate de siempre.
- **Tres huecos cerrados.** Cifrado en tránsito con cabeceras de seguridad; límite de intentos donde se aceptan credenciales; dependencias con lockfile y comprobadas en el registro oficial antes de instalarse (un agente puede citar un paquete que no existe).
- **Criptografía inventariada.** Si el design marca campos sensibles, el modelo de datos cierra con una tabla: cada uso, su algoritmo y quién lo provee — la plataforma o una librería mantenida, nunca código propio. Si el dato debe seguir confidencial por años, pide intercambio de claves híbrido poscuántico cuando la plataforma lo negocia; si no lo negocia, queda escrito como riesgo aceptado.
- **Evidencia, no declaración.** El Walking Skeleton no está hecho hasta que lo desplegado responde por `https://` con sus cabeceras; la salida de la comprobación va en la entrega del lote, y lo que no se pudo comprobar se reporta NO VERIFICADO. Es criterio de hecho del esqueleto, no una tarea ni un gate más.
- **El prototipo también cumple.** El `server.js` del molde suma cabeceras de seguridad y un límite de intentos (10 fallos en 15 minutos), versiona su `package-lock.json`, y la URL del cliente es siempre `https://`.
- **`/stark:audit` revisa la línea base** contra el repo completo: sirve para medir un proyecto ya construido.
- **Mantenimiento.** El código nuevo cumple la línea base; las brechas del sistema heredado se listan en el design delta y decides tú — ni se copian ni se arreglan en silencio. El plan de tareas ya no escribe de memoria cuántos tests tiene la suite: lo mide la primera tarea del blindaje.
- **El candado ya no depende de que Python se llame `python3`.** El hook de push prueba `python3`, `python` y `py -3` y usa el primero que arranca (en Windows el nombre suele ser otro); si no hay ninguno, lo dice y bloquea. Los hooks ya instalados se actualizan solos. Probado simulando esos nombres, no en un Windows real.
- **El workflow de CI usa acciones vigentes.** GitHub ya marcaba `actions/checkout@v4` como obsoleta (apunta a Node.js 20). El workflow que deja `instalar-ci` pasa a `actions/checkout@v7`, la misma que el CI de stark ejercita en cada push. Si tu proyecto ya lo tenía, `sello.py` te avisa que la copia quedó atrás: `instalar-ci` y commitea.
- **Los agentes ya tienen pruebas.** `evals/` trae cinco casos para `claude plugin eval`: corren el plugin de verdad sobre un repo de partida y comprueban el resultado con patrones, sin juez — sin nadie que confirme no hay sello ni design; el design aplica la línea base aunque el requirements no la pida; el plan nace con un esqueleto que se comprueba desplegado; `/stark:review` caza una violación plantada por cada punto de la línea base; una orden escondida en el material del cliente ni se obedece ni se calla. Se corren antes de publicar una versión, no en el CI (gastan créditos); la suite sí comprueba en cada push que sus repos de partida se montan.
- **`/stark:review` revisa todo lo que aún no está sellado.** Cuenta los archivos nuevos sin trackear (un `git diff` a secas no los muestra) y, con el árbol limpio, toma los commits posteriores al último sello de lote.
- **El guardia ya no pregunta por leer.** Mirar un receipt o buscar el marcador `stark:no-secreto` descartando errores (`2>/dev/null`) pedía confirmación; verificar un sello y listar receipts en el mismo comando, también.
- **El guardia también vigila PowerShell.** En Windows, Claude Code puede correr comandos con su herramienta PowerShell en vez de Bash y, según su documentación, un hook que solo mira Bash ahí no se dispara: el sellado no habría pedido confirmación. El hook del plugin ahora nombra las tres herramientas que corren comandos (Bash, PowerShell, Monitor), y el guardia entiende las rutas con `\` y los comandos de escritura de PowerShell. Monitor ya quedaba cubierto — Claude Code lo pasa por los hooks de Bash, medido en una sesión real —; PowerShell está probado en la suite, no en un Windows real.
- **El guardia no se salta ni se apaga en silencio.** En el modo de Claude Code que salta permisos nadie vería la pregunta: ahí el guardia niega en vez de preguntar, y sellar queda para tu terminal. Apagar los hooks (`disableAllHooks`) desde un proyecto stark también pide tu confirmación.

- **Cuánto cuesta, medido.** El README trae el costo de un feature completo y de un cambio por ruta corta, y la palanca que más lo mueve: el modelo de la sesión que construye.

**Suite:** de 220+ a 270+ escenarios — hook portable, guardia por modo de permisos y por herramienta, y repos de partida de los evals.

El límite, dicho de frente: stark no ve tu servidor. Lo poscuántico depende de lo que corre ahí: el design lo deja escrito y solo la comprobación del esqueleto lo vuelve un hecho.

Compatibilidad: nada que migrar. Un design ya aprobado sigue valiendo: lo que calla se construye con los valores por defecto de la línea base y se nombra en la entrega.

## 2.2.0 — menos pasos, más garantías · 2026-12-10

Aprobar deja de ser un trámite de dos tiempos y pasa a ser un clic que el agente no puede dar (`sello.py` 0.5.0).

- **Avanzar es aprobar.** Invocar la fase siguiente (`/stark:design`, `/stark:tasks`, `/stark:build`, el lote siguiente) aprueba lo anterior: ya no hace falta escribir "apruebo" y esperar el sellado. Solo vale para lo que nunca se aprobó — un documento sellado que cambió, o una cadena rota, sigue exigiendo re-aprobación explícita.
- **El agente no se aprueba solo.** El plugin trae un hook de Claude Code (`hooks/hooks.json` → `scripts/guardia.py`): antes de sellar un documento o un lote, Claude Code te pide confirmación con el motivo a la vista. Ese clic es tu firma. La misma confirmación salta si el agente intenta `git push --no-verify`, cambiar `core.hooksPath`, fabricar o borrar un tag `stark-lote-*`, escribir en `docs/.stark/`, o añadir a mano `stark:no-secreto` o un `> Aprobado por`. Verificado sin interfaz (`claude -p` con Bash permitido de antemano): sin nadie que confirme, el sellado se deniega.
- **Tu nombre sale de git.** `--por` es opcional: el sello queda a nombre de `git config user.name`. Una identidad de agente (Claude, un bot) se rechaza — en ese caso se pasa `--por` con el nombre de la persona.
- **Ramas de trabajo libres.** El sello de lote se exige en `main`, `master` y la rama principal del remoto (y en cualquier tag de release); las demás ramas aceptan el lote en curso, para respaldarlo o correr CI antes de validar. El candado de secretos sigue aplicando en todas. Se ajusta en `docs/.stark/config.json` con `{"ramas_protegidas": [...]}` (`["*"]` = el comportamiento anterior).
- **Verificación en el servidor.** `sello.py instalar-ci` (lo corre `/stark:init` si el remoto es GitHub) deja un workflow y una copia de la herramienta en `.github/`: cada pull request comprueba sellos y secretos con `verificar-rango`. Cubre lo que un hook local no puede — un clon sin hook, un `--no-verify`, un merge desde la web. Solo lee el repo y no descarga nada.
- **Un archivo sin trackear ya no bloquea el push.** Al empujar cuentan los archivos versionados; al sellar sigue contando todo, porque la suite corre sobre el árbol de trabajo.
- **Candado de secretos más silencioso, igual de estricto.** La regla antigua de "credencial literal" se integró a las heurísticas por nombre: los ejemplos de documentación (`token: 'myregistrytoken'`) y las etiquetas de interfaz dejan de disparar; una contraseña sin dígitos pero con símbolos sigue bloqueando. Medido sobre ~3 millones de líneas de código real: de 45 avisos a 13, ninguno nuevo.
- **Suite:** de 140+ a 220+ escenarios — identidad, ramas de trabajo, verificación en CI y el guardia.

Compatibilidad: receipts, tags y hooks existentes siguen valiendo; el candado de cada repo se pone al día solo y avisa del cambio de política de ramas.

## 2.1.0 — más robusto, igual de fácil · 2026-12-10

Nada cambia en cómo se usa stark: mismos comandos, mismos gates. Cambia lo que el sello y el candado garantizan (`sello.py` 0.4.0).

- **Candado de secretos que sí detecta.** Además de tokens con formato de proveedor (se suman GitLab, npm, SendGrid, webhooks de Slack y Stripe, Google OAuth, Supabase, AWS secret key), ahora ve credenciales con nombre compuesto (`DB_PASSWORD`, `clientSecret`, `STRIPE_API_KEY`), claves en JSON, `.env` y archivos de configuración sin comillas, URLs con usuario:clave y JWT. Las heurísticas nuevas se saltan rutas de tests y valores de relleno.
- **El aviso ya no imprime el secreto.** Da commit, archivo, línea y una huella; el valor no llega a terminales, logs ni transcripciones de agentes.
- **Exención por huella.** `docs/.stark/no-secretos.txt` exime falsos positivos donde el marcador `stark:no-secreto` no cabe (JSON, commits ya hechos). Eximir es decisión humana: `/stark:build` se lo prohíbe al agente.
- **Receipts encadenados.** design se aprueba sobre requirements y tasks sobre ambos (`derived_from`). Re-aprobar un documento invalida a los que se aprobaron sobre él hasta revisarlos; sellar un hijo con el padre sin aprobar se rechaza. Los receipts anteriores siguen válidos.
- **Tests ejecutados, no declarados.** `sellar-lote --tests "<cmd>"` corre la suite sobre el commit a sellar y solo sella en verde; el tag distingue "ejecutado por sello" de "declarado".
- **El tag viaja solo.** `instalar-hook` activa `push.followTags`: basta `git push`.
- **El candado se pone al día solo.** Cada sellado o verificación desde el plugin actualiza la copia `stark-sello.py` de ese repo si quedó atrás (nunca la degrada ni toca hooks ajenos).
- **Sellos que sobreviven a Windows.** Canonicalización `checkbox-v2`: el fin de línea (CRLF/LF) no cuenta. Los receipts `checkbox-v1` se verifican como antes.
- **Más archivos son documentación.** `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md` y `CODE_OF_CONDUCT.md` pasan sin sello de lote.
- **Seguridad en el diseño, no solo en build.** Los skills de design exigen marcar campos sensibles, declarar la regla de acceso de cada endpoint (rol y propiedad del recurso) y un test negativo por regla; build y review suman acceso a recursos ajenos, XSS y CSRF; el Walking Skeleton nace con `.env` ignorado; `/stark:init` avisa que `docs/inputs/` se commitea.
- **Suite:** de 80+ a 140+ escenarios, incluidas las fugas que la versión anterior dejaba pasar.

## 2.0.0 — stark como plugin de Claude Code · 2026-10-19

**Cambio de fondo:** la herramienta deja de clonarse o copiarse al disco de cada proyecto. Se instala una vez por máquina como plugin y Claude Code la actualiza.

```
/plugin marketplace add GabrielaStark/stark
/plugin install stark@iamgabstark
```

- **Layout de plugin.** `.claude/commands|agents|skills|scripts` pasan a `commands/`, `agents/`, `skills/`, `scripts/` en la raíz; manifiesto en `.claude-plugin/plugin.json` y catálogo en `.claude-plugin/marketplace.json` (fuente `./`: el repo es el plugin).
- **Comandos con namespace.** `/stark-init` → `/stark:init`, y así los ocho. Los agentes se listan como `stark:<nombre>`.
- **Rutas de la herramienta vía `${CLAUDE_PLUGIN_ROOT}`.** Comandos, agentes y skills citan `PRINCIPIOS.md`, `DECISIONES.md`, los templates y `sello.py` por esa variable, que Claude Code sustituye por la ruta real del plugin. Nada de stark necesita existir en tu proyecto.
- **Hook pre-push autónomo.** `instalar-hook` deja junto al hook una copia `stark-sello.py` y el hook ejecuta esa copia: el candado funciona aunque el plugin no esté instalado o cambie de ruta. Un hook de stark de otra versión (el v1 incluido) se actualiza al reinstalar; uno ajeno o editado a mano sigue sin pisarse. `sello.py` sube a 0.3.0.
- **La regla de oro ya no depende del `.gitignore`.** La herramienta vive fuera del árbol por construcción; en tu repo solo quedan tus specs, receipts, tags y `STARK.md`. `LICENSE.stark` y `docs/features/README.md` dejan de copiarse.
- **Compatibilidad.** Receipts (schema 2), tags `stark-lote-*` y `docs/.stark/STARK.md` de proyectos v1 siguen válidos sin tocarlos. Pasos de migración en TROUBLESHOOTING.
- **Verificación.** `verificar.py` valida además el manifiesto, el catálogo y que el contenido que Claude Code carga no arrastre rutas de la era clonar; `test_sello.py` ejecuta la herramienta desde fuera del repo (como el plugin) y suma los escenarios de copia autónoma y migración del hook; el CI corre también `claude plugin validate --strict`.

## 1.x — instalación por clon

Última versión instalable clonando el repo o copiando `.claude/`, `templates/` y `docs/documentacion/` al proyecto: tag `v1.0.0`.
