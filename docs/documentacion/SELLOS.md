# Sellos y candados de stark

> Cómo funciona la evidencia de stark (RDD, Receipt-Driven Development — desarrollo guiado por comprobantes) y hasta dónde llega. El resumen está en el [README](../../README.md#cómo-te-protege); para usar stark no necesitas leer esto.

Ninguna validación sin evidencia verificable: no basta con que el agente diga "ya quedó" — cada aprobación deja huella escrita en el repo.

## Estado

**Estado: experimental.** La mecánica funciona y está testeada, pero es joven y sigue bajo auditoría adversarial externa. Trátala como evidencia fuerte de proceso, no como única línea de defensa.

## Blindar tu proyecto del todo

**Para blindar tu proyecto del todo** (dos ajustes en el hosting de **tu** repo, no en stark): protege los tags `stark-lote-*` para que nadie pueda borrarlos ni moverlos desde la web, y marca como obligatorio para mergear el check `sellos` — el workflow que `/stark:init` deja en `.github/` (`sello.py instalar-ci`) y que verifica en cada pull request lo mismo que el hook. El candado local es un hook de git — vive en cada clon y `--no-verify` lo salta; esas dos reglas del servidor cubren ese descuido, no a quien edita el workflow de sellos en su propio pull request (queda a la vista en el diff: lo frena tu revisión).

## Los dos sellos

En stark son **dos sellos**, con una autoridad ejecutable (`scripts/sello.py`, dentro del plugin) que no se desincroniza por accidente — a diferencia de una línea de Markdown, el receipt deja de coincidir en cuanto el documento cambia:

1. **Sello de documento** — al aprobar requirements, design o tasks, el gate corre `sello.py sellar-doc`: estampa `> Aprobado por [nombre] — fecha` en el header (tu nombre sale de tu identidad de git) y genera un **receipt** (schema versionado) con el hash sha256 del contenido aprobado, atado a la ruta canónica del artefacto (en `docs/.stark/receipts/`, se commitea). La fase siguiente recalcula el hash: si cambió una coma después de la aprobación, se bloquea y se re-aprueba. Marcar checkboxes `[x]` en el plan NO invalida el sello — el estado de las tareas no es contenido aprobado; re-sellar exige el flag explícito `--re-sellar`; y un receipt no es transferible entre rutas. Los receipts van **encadenados**: design se aprueba sobre requirements, y tasks sobre ambos — si un documento se re-aprueba, los que se aprobaron sobre él dejan de verificar hasta revisarse. El fin de línea tampoco cuenta: un clon en Windows (CRLF) verifica igual.
2. **Sello de lote** — al cerrar cada lote de build, `sello.py sellar-lote` sella el commit exacto con un **annotated tag** (`stark-lote-<id>`; en mantenimiento, `<feature>-<n>`). Exige working tree limpio; con `--tests "<cmd>"` ejecuta antes la suite sobre ese commit y solo sella en verde. El tag no modifica el árbol validado y cubre los commits del lote. El **hook pre-push** lo hace cumplir:
   - Valida **cada commit que llega a una rama protegida** — `main`, `master` y la principal del remoto; se cambia en `docs/.stark/config.json`. Código sin sellar no pasa: ni por otra rama, ni tras un revert, ni renombrado hacia `docs/`.
   - Los tags de lote son inmutables vía push: el hook rechaza borrarlos y moverlos (la inmutabilidad total exige tags protegidos en el servidor).
   - **La evidencia viaja con el código**: el tag va en el mismo push o ya existe en el remoto. `instalar-hook` activa `push.followTags`, así que viaja solo con `git push`.
   - Las demás ramas son **de trabajo**: el lote en curso se empuja ahí sin sello (respaldo, CI); el sello se exige cuando llega a la protegida.
   - Los commits que solo tocan documentación pasan sin sello. El candado se activa con el primer sello; si el repo tiene sellos y a un clon le falta el hook, el siguiente sellado o verificación desde el plugin lo instala.
   - El hook ejecuta una copia autónoma, `stark-sello.py`, que vive en `.git/hooks/` (git no la versiona): el candado no depende del plugin, y la copia se pone al día sola.

## Cobertura del plan y evidencia por criterio

**Ningún requisito se queda sin plan ni sin prueba.** Un `tasks.md` no se sella si deja un criterio del requirements sin la tarea que lo cumple o sin la tarea de pruebas que lo verifica (en mantenimiento, también cada invariante con su tarea). Lo comprueba `sello.py` leyendo los footers de trazabilidad, y el plugin se lo avisa al agente de tareas antes de que termine: el plan te llega completo, sin pasos tuyos. Lo que decidas dejar fuera queda escrito en el plan (`_Sin cubrir: 3.2_` y el motivo) y lo apruebas con él. Y al cerrar cada lote, cada criterio que el lote prueba debe tener una prueba que lleve su número (`[1.2]`) y que pase en ese commit, o estar declarado de aceptación manual en el plan — tu firma del lote es la aceptación. Si falta, el lote queda pendiente de sello y el mensaje dice qué criterio; el agente lo resuelve antes de enseñarte el lote. El tag guarda qué prueba respalda cada criterio. Límite: comprueba que la prueba existe, nombra el criterio y pasó, no que de verdad lo verifique — eso lo validas tú en cada lote.

**Las reglas de «siempre» y «nunca» se prueban con cientos de casos.** Quién puede ver o cambiar qué, qué transiciones de estado son válidas y los cálculos de dinero no se demuestran con un ejemplo: el agente los prueba con casos generados en cantidad, y una prueba recorre todas las rutas para comprobar que ninguna responde sin sesión ni entrega lo ajeno. Sin pasos tuyos; el resto de los criterios lleva pruebas normales.

## El agente no se aprueba solo

**El agente no se aprueba solo.** Apruebas tú: diciéndolo o **invocando la fase siguiente** — avanzar es aprobar. En ambos casos, cuando el agente va a sellar, Claude Code te detiene y te pide confirmarlo con el motivo a la vista: ese clic es tu firma. Lo impone un hook del propio plugin (`hooks/hooks.json` → `scripts/guardia.py`), que pide la misma confirmación si el agente intenta `git push --no-verify`, fabricar a mano un tag de lote, tocar `docs/.stark/` o los archivos del candado (el hook, su copia, la verificación de CI) o eximir una línea del candado de secretos. Avanzar solo aprueba lo que nunca se aprobó: un documento sellado que cambió, o una cadena rota, exige re-aprobación explícita.

## El candado de secretos

El mismo hook pre-push monta además un **candado de secretos**: cada commit que se empuja — a cualquier rama o tag — se escanea — tokens con formato de proveedor, private keys, credenciales asignadas (también con nombre compuesto como `DB_PASSWORD` o dentro de un JSON), claves en `.env` y archivos de configuración, URLs con usuario:clave y JWT. Corre siempre — con o sin sellos — y también sobre `docs/`, donde la exención RDD no aplica: una credencial pegada en un requirements es una fuga igual. El aviso nunca imprime el valor (acabaría en logs y transcripciones): da archivo, línea y una huella. Un falso positivo lo exime una persona — marcando la línea con `stark:no-secreto`, o añadiendo la huella a `docs/.stark/no-secretos.txt` cuando el archivo no admite comentarios o el commit ya está hecho —; un secreto real no se borra, se **rota** — git no olvida. Límites, de frente: el diff propio de un merge no se escanea, las heurísticas se saltan rutas de tests y todo el candado prioriza precisión sobre exhaustividad. Es contra el descuido: no sustituye el escaneo de secretos de GitHub ni una herramienta dedicada (p. ej. gitleaks).

## Pruebas reproducibles

Las pruebas que sostienen el claim son **reproducibles por cualquiera**: `python3 scripts/test_sello.py` monta repos git temporales (remotos bare y hooks reales, `core.hooksPath`, multi-remoto, repos SHA-256) y ejercita más de 730 comprobaciones — incluidos todos los probes de la auditoría externa que rompieron la versión anterior de esta mecánica. El CI las corre en cada push, con Python 3.9 y 3.12.

Con eso, cualquiera con la herramienta (el plugin, o la copia `stark-sello.py` que el hook deja en `.git/hooks/`) que abra un proyecto hecho con stark puede verificar **qué contenido exacto se aprobó, cuándo y a nombre de quién — y que lo validado es exactamente lo entregado** — sin acceso al chat donde ocurrió.

## La firma de origen

**La firma de origen**: junto con esa evidencia viaja una sola pieza de atribución — el primer sello del repo genera `docs/.stark/STARK.md`, una nota única que dice que el proyecto se elaboró con stark (herramienta de **@iamgabstark_**, con link a este repo) y le explica a quien lo mantenga qué son los receipts y los tags y cómo verificarlos. Deliberadamente no invasiva: un solo archivo junto a los receipts, ni una línea en tu código ni en tu README, y una sola vez — si la eliminas, no se regenera.

## Los límites, dichos de frente

- El sello *registra* la identidad del aprobador — no la firma criptográficamente.
- Con `sellar-lote --tests` la suite la ejecuta sello y el tag lo dice; sin el flag, `Tests: PASS` es una declaración que garantiza el gate humano, no el script. `--invariantes` es siempre una declaración, y el tag lo dice: `Invariantes: PASS (declarado por quien aprueba; sello no las verificó)`.
- Como todo hook de git, el candado es por clon (lo instala `/stark:init`) y `--no-verify` lo salta: es un candado contra el descuido y la deriva — que es como fallan los agentes —, no contra la mala fe de quien tiene las llaves del repo.
- Un clon con el hook commiteado (husky) pero sin stark empuja sin verificar: el hook avisa y deja pasar; el respaldo es la verificación en pull requests.
- Un receipt o un tag con el formato correcto los puede fabricar cualquiera con escritura al repo: el sello autentica **consistencia** (qué contenido, qué commit), no autoría. La autoría la protegen el control de acceso, la revisión de PRs y las reglas del servidor (el check `sellos` obligatorio, los tags protegidos).
- El guardia que te pide confirmar cada sellado es un hook de Claude Code que lee el texto del comando sin ejecutarlo: frena al agente descuidado, no ve dentro de un script propio ni de un comando ofuscado.
- Verificado en sesiones reales: en la interactiva aparece el diálogo con el motivo y solo ofrece Sí o No — sin «no volver a preguntar» —, también con Bash permitido de antemano y con ediciones auto-aceptadas; sin interfaz (`claude -p`), donde nadie puede confirmar, el sellado se deniega. En el modo que salta permisos el guardia no pregunta: niega (probado en la suite, no en una sesión real).
- Vigila las tres herramientas que corren comandos — Bash, PowerShell (Windows) y Monitor: Bash y Monitor, verificados en sesiones reales; PowerShell, solo en la suite.
- La exención de documentación es política deliberada (specs y prototipo viajan libres): si tu `docs/` contiene código desplegable, ajústala en `sello.py`.

Honestidad de posicionamiento: RDD es una disciplina emergente de la era de agentes de IA, sin autor canónico ni estándar consagrado (a diferencia de SDD). stark no la presume: la implementa.
