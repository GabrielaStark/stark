# Troubleshooting de stark

Soluciones a los problemas más comunes durante el uso de stark, agrupadas en generales (aplican a cualquier caso de uso) y específicas de mantenimiento. Para el camino feliz ve a [QUICKSTART.md](QUICKSTART.md); para el detalle exhaustivo, [REFERENCIA.md](REFERENCIA.md).

---

## General (todos los casos de uso)

### "Los subagentes no aparecen al ejecutar `/agents`"

**Posibles causas:**

- **Plugin no cargado:** en `/plugin` el plugin `stark` debe aparecer habilitado; si no, `/plugin install stark@iamgabstark`. Carga en la siguiente sesión o tras `/reload-plugins`. Los agentes del plugin se listan con su namespace (`stark:analista-entrevistas`).
- **`/plugin` no está disponible** ("isn't available in this environment"): estás en la app de Claude, que no muestra ese panel. Instala o actualiza desde la terminal: `claude plugin marketplace add https://github.com/GabrielaStark/stark.git` y `claude plugin install stark@iamgabstark` (o `claude plugin update stark@iamgabstark`). Si falla con "SSH authentication failed", quita el catálogo (`claude plugin marketplace remove iamgabstark`) y agrégalo con esa dirección HTTPS.
- **Copia del plugin vieja o dañada:** `/plugin update stark@iamgabstark`; si sigue igual, desinstálalo y vuelve a instalarlo desde `/plugin`. No edites los archivos del plugin: viven en la caché de Claude Code y se reemplazan al actualizar.
- **Versión de Claude Code muy vieja:** actualiza con `claude update`.

### "El agente no aplica las reglas del SKILL"

**Posibles causas:**

- Tu versión de Claude Code no conoce el campo `skills:` de los subagentes, con el que cada agente carga su skill. **Solución:** `claude update` y abre una sesión nueva.
- Corriste el agente fuera de su comando: usa el comando de la fase (`/stark:requirements`, `/stark:design`, `/stark:tasks`), que elige el agente y el skill según tu caso.

### "El agente quiere inventar en lugar de preguntar"

Esto pasa cuando:

- El plugin no está cargado en esta sesión: revisa `/plugin`; tras instalar o actualizar, `/reload-plugins`.
- Tu cuenta no tiene acceso a Opus: los subagentes lo piden siempre (`model: opus`).
- El material que cargaste en `docs/inputs/` es muy parco — si tienes poco contexto, el agente tiene poco con qué identificar huecos.

**Mitigación inmediata:** dile explícitamente "no rellenes huecos, hazme preguntas numeradas sobre cualquier ambigüedad".

### "El `requirements.md` me quedó enorme (100+ Requirements)"

El feature es demasiado grande. Pártelo:

1. Identifica subdominios funcionales (ej. "autenticación", "cálculo de impuestos", "exportación de reportes").
2. Crea un repo o sub-feature por cada uno, con su propio `requirements.md` / `design.md` / `tasks.md`.
3. Documenta las dependencias entre sub-features en un archivo raíz.

**Heurística:** si tu `requirements.md` pasa de 30–40 Requirements, ya es demasiado para un solo ciclo.

### "Hay contradicciones entre `requirements` y `design`"

Probablemente cambiaron requirements después de aprobar design (o viceversa) y no se sincronizó. Solución:

1. Vuelve a la fase que cambió primero.
2. Vuelve a ejecutar la siguiente fase con el cambio.
3. No edites manualmente `design.md` sin volver a validar contra `requirements.md`.
4. Re-aprueba y re-sella cada documento que cambió: pídele a Claude que lo re-selle (`sello.py sellar-doc <doc> --re-sellar`; te pedirá confirmarlo) o hazlo tú con la copia del hook: `python3 .git/hooks/stark-sello.py sellar-doc <doc> --re-sellar`. Sin eso, el gate de la fase siguiente te va a bloquear (el receipt ya no coincide) — y con razón.

**Anti-patrón:** tratar de "remendar" el `design.md` a mano para que cuadre con el nuevo requirement. Casi siempre rompe la trazabilidad.

### "El gate me bloquea: 'el documento CAMBIÓ después de aprobarse'"

Es el sello RDD haciendo su trabajo: el receipt (`docs/.stark/receipts/`) guarda el hash sha256 de la versión aprobada, y el documento actual ya no coincide.

1. Mira el diff del documento: ¿qué cambió y quién lo cambió?
2. Si el cambio es legítimo, re-apruébalo y re-sella: `sello.py sellar-doc <doc> --re-sellar` (desde el plugin, o `python3 .git/hooks/stark-sello.py ...`). Invocar la fase siguiente no basta aquí: avanzar solo aprueba lo que nunca se aprobó.
3. Si nadie sabe de dónde salió el cambio, eso es un hallazgo — investiga antes de re-sellar. No re-selles "para que pase".

### "El gate me bloquea: 'cadena rota'"

El documento coincide con su sello, pero se aprobó **sobre** otro que después se re-aprobó (design sobre requirements; tasks sobre design y requirements). Es la válvula de retorno haciendo su trabajo: lo de abajo pudo quedar desfasado.

1. Revisa el documento contra la versión vigente del que cambió.
2. Si sigue valiendo tal cual (o tras ajustarlo), re-apruébalo y re-sella con `--re-sellar`. De arriba hacia abajo: primero design, luego tasks.

### "El sellado del plan me bloquea: 'no cubre todo lo aprobado'"

El `tasks.md` deja algo del requirements sin cubrir, y el mensaje dice qué: un criterio que ninguna tarea cita, uno que solo cita la tarea que lo implementa (falta la de pruebas), una invariante sin tarea, o una cita a un criterio que no existe.

1. Lo normal es que no lo veas: el plugin se lo avisa al agente de tareas antes de que termine, y él completa el plan. Si llegó hasta ti, pídele al agente que lo complete (`/stark:tasks`) y vuelve a revisarlo.
2. Cada criterio se cita en el footer `_Requirements:` de la tarea que lo cumple y de una tarea de pruebas (título con `Tests`, `Blindar`, `Validar` o `Verificar`); cada invariante, en un `_Invariants:`.
3. Si decidiste dejar algo fuera de este plan, que quede escrito en él: una línea `_Sin cubrir: 3.2_` seguida del motivo. Lo apruebas junto con el plan.

`sello.py cobertura <tasks.md>` lo comprueba sin sellar. No aplica en ruta corta ni a documentos sin la numeración del método. Los planes sellados antes de la 2.6 siguen valiendo: la cobertura se exige al sellar o re-sellar.

### "El sello del lote dice: 'criterios sin una prueba que los nombre'"

Un criterio que prueban las tareas del lote no tiene una prueba que lleve su número, o la que lo tiene está omitida (`skip`).

1. Lo normal es que no lo veas: el agente lo comprueba (`sello.py evidencia`) antes de enseñarte el lote.
2. Se resuelve nombrando la prueba que ya lo demuestra — `[1.2]` en su nombre, o en un comentario en su misma línea — o escribiendo la que falta.
3. Si ese criterio no se puede probar en automático (cómo se ve algo, un texto legal), se declara en el plan `_Aceptación manual: 1.2_` con su motivo. Es un cambio al plan: se re-aprueba.

Sin `--tareas`, o en planes aprobados antes de la 2.6, el lote se sella como siempre.

### "git me bloquea el push (código sin sellar / working tree sucio)"

El hook pre-push revisa cada commit que llega a una rama protegida — `main`, `master` y la principal del remoto — y solo deja pasar código sellado (los pushes que solo tocan documentación pasan libres — aunque el candado de secretos sí los revisa, ver la entrada siguiente — y el candado se activa con el primer sello).

- Si es trabajo en curso que solo quieres respaldar o pasar por CI: empújalo a una rama de trabajo (cualquiera que no sea protegida) — ahí no se exige sello. Para cambiar cuáles son protegidas: `{"ramas_protegidas": ["main", "release/*"]}` en `docs/.stark/config.json` (`["*"]` = todas).
- Si empujas un lote validado: commitea o descarta los cambios pendientes (los archivos sin trackear no bloquean el push, sí el sellado), `sello.py sellar-lote <id>` (`<feature>-<n>` en mantenimiento; lo corre `/stark:build`, o tú con `python3 .git/hooks/stark-sello.py`), y empuja con `git push` — el tag viaja solo (`push.followTags`, lo activa `instalar-hook`); si lo desactivaste: `git push <remoto> <rama> refs/tags/stark-lote-<id>`.
- Si ya habías sellado y después cambiaste el commit (`git commit --amend`, `git rebase`, `git pull --rebase`): el sello vale para el commit exacto y no se mueve. Revalida y sella el commit actual con otro id (`sellar-lote <id>b`). Para traer lo del remoto sin perder el sello, integra con fusión (`git pull --no-rebase`): una fusión limpia no pide sello propio.
- Si el bloqueo te sorprende, esa sorpresa es el punto: algo cambió después de la validación. Revalida con el humano antes de entregar.
- Si sacaste la rama de `ramas_protegidas` y el push trae código: `Esta rama sigue protegida`. El cambio de config surte efecto cuando ya está en esa rama del remoto: empuja primero el config solo (pasa como documentación) y luego el código. Si así dejas `main`, `master` o la principal sin candado, cada push a ella lo avisa (`… rama principal SIN candado de sellos`).
- `git push --no-verify` salta el candado — úsalo solo sabiendo que rompes la cadena de evidencia.

### "git me bloquea el push: 'posibles CREDENCIALES'"

Es el candado de secretos del mismo hook: escanea cada commit empujado — docs incluidos, ahí la exención de documentación no aplica — buscando tokens con formato de proveedor, private keys, credenciales asignadas (también con nombre compuesto como `DB_PASSWORD` o dentro de un JSON), claves en `.env` y archivos de configuración, `export`/`ENV`/`ARG` con nombre de credencial, cadenas de conexión (`;Password=`, `AccountKey=`, jdbc `?password=`), URLs con usuario:clave y JWT. El aviso no muestra el valor: te da commit, archivo, línea y una huella.

1. Si es una credencial real: NO basta borrarla del archivo — git no olvida. Sácala del historial (reescribe los commits aún no empujados) y **rótala**: un secreto que tocó un commit se invalida y se genera uno nuevo, que vive en una variable de entorno.
2. Si es un falso positivo (ejemplo en docs, clave de desarrollo): añade `stark:no-secreto` como comentario en esa línea, o — si el archivo no admite comentarios o el commit ya está hecho — añade la huella del aviso a `docs/.stark/no-secretos.txt` (una por línea) y vuelve a empujar. Esa decisión es tuya: el agente no exime.
3. El candado corre siempre, haya sellos o no, y revisa lo que viaja por cualquier rama o tag. Se salta las rutas de tests en sus heurísticas y prioriza precisión sobre exhaustividad: es contra el descuido y no sustituye el escaneo de secretos de GitHub ni una herramienta dedicada (p. ej. gitleaks).

### "Claude Code me pide confirmar cada sellado"

Es a propósito: sellar es tu firma, y el plugin no deja que el agente la ponga por ti. Un clic por gate — y a cambio ya no hace falta escribir "apruebo": invocar la fase siguiente y confirmar es todo. Lo mismo te pregunta si el agente intenta `git push --no-verify`, crear a mano un tag `stark-lote-*`, escribir en `docs/.stark/` (leerlo no pregunta), tocar a mano el candado (el hook pre-push, su copia `stark-sello.py`, la verificación de CI en `.github/`) o eximir una línea del candado de secretos. Cuando el que los instala es `sello.py` (`/stark:init`), no pregunta. Si no reconoces lo que vas a confirmar, no confirmes. En el modo que salta permisos no hay a quién preguntar: ahí el plugin lo niega y sellas tú desde la terminal (`python3 .git/hooks/stark-sello.py sellar-lote <id> --tests "<suite>"`).

### "sello dice que la identidad de git es la de un agente"

El sello queda a nombre de `git config user.name`, y en ese entorno (típico de sesiones en la nube) git está configurado con la identidad del agente. Dile a Claude tu nombre — lo pasará con `--por "Nombre Apellido"` — o configura tu identidad de git en ese clon.

### "El check `sellos` falla en mi pull request"

Es la verificación en el servidor (`.github/workflows/stark-sellos.yml`): el pull request trae código sin sellar o una posible credencial. Valida el lote, séllalo y empuja — el tag viaja con `git push` — o, si es una credencial, sigue la entrada de arriba. Si el plugin se actualizó y `sello.py` avisa que la copia de CI quedó atrás: `sello.py instalar-ci` y commitea. El check corre con la copia de la rama base; si tu pull request toca `.github/stark-sello.py` o el workflow, lo anota con un aviso para que se revise a mano.

### "La entrega del esqueleto dice NO VERIFICADO, o que la plataforma no negocia el intercambio poscuántico"

**NO VERIFICADO** significa que no hubo con qué comprobarlo — un `openssl` anterior a 3.5, por ejemplo, no conoce el grupo `X25519MLKEM768` —: stark no lo da por hecho. Compruébalo con un cliente actual o deja el pendiente a la vista.

**No lo negocia** no es un fallo del lote: el design ya lo dejó escrito como riesgo aceptado mientras la plataforma no lo ofrezca. Si el dato lo amerita, cambia de plataforma o pon delante un proxy que sí lo negocie (protege el tramo entre el usuario y ese proxy). El resto del cifrado — TLS, cifrado en reposo, hash de contraseñas — no depende de esto.

### "Ya tenía un hook pre-push propio y stark no quiere instalarse"

`instalar-hook` no pisa un hook ajeno (el de tu equipo, el de git-lfs) ni uno de stark editado a mano. Uno de stark de otra versión, el v1 incluido, sí lo actualiza solo. Con un hook ajeno sale en rojo y te da la línea que hay que pegar:

```
❌ SELLO: ya existe un hook pre-push ajeno en <ruta>/pre-push — no lo piso. Para que también corra el candado de stark,
   pega en él esta línea, antes de sus propios comandos (con eso basta: la copia que ejecuta ya está en este clon):
```

- Copia la línea que te imprima (es la de tu versión) y pégala **antes** de los comandos de tu hook. Pegada después de un comando que lee las refs (como `git lfs pre-push`), stark no ve nada que verificar.
- Con husky 8, va después de la línea que carga `_/husky.sh`; en el hook de git-lfs, justo después del `#!`.
- Vuelve a correr `instalar-hook`: debe decir `tu hook pre-push (…) ya llama al candado de stark`.
- Si se lo pides al agente, Claude Code te pedirá confirmarlo: tocar el hook a mano es una decisión tuya.

### "Uso husky (o una carpeta de hooks versionada)"

`instalar-hook` deja el hook en `.husky/pre-push` (o en la carpeta de `core.hooksPath` de tu repo) y su copia `stark-sello.py` en `.git/hooks/`, fuera de tu árbol. Te pide un paso:

```
   Falta un paso tuyo: commitea .husky/pre-push como tus demás hooks de husky.
```

Ese commit no pide sello de lote mientras el hook sea el de stark sin editar. Un hook versionado nunca se reescribe solo: si una actualización de stark lo deja atrás (o falta), cada sellado o verificación lo avisa en una línea y lo pones al día con `instalar-hook` y un commit.

### "instalar-hook dice que git toma los hooks de una carpeta COMPARTIDA"

Tu `core.hooksPath` es global (o de sistema): todos tus repos usan la misma carpeta de hooks. stark no instala ahí, porque el candado correría en todos ellos. El mensaje termina con la orden exacta para este repo:

```
   Para que este repo use los suyos (los de esa carpeta dejarán de correr aquí), corre tú esto y repite instalar-hook:  git config --local core.hooksPath "<ruta>/.git/hooks"
```

Córrela solo si quieres que este repo deje de usar la carpeta compartida. Mientras no lo hagas, cada sellado o verificación te recuerda en una línea que el clon está SIN candado pre-push.

### "Al empujar sale: 'el candado de sellos no está instalado en este clon'"

```
stark: el candado de sellos no está instalado en este clon: este push NO se verificó. Para instalarlo: /stark:init (plugin stark de Claude Code).
```

El hook venía commiteado (husky, `.githooks`), pero este clon no tiene la copia `stark-sello.py`: típico de quien no usa stark. El push pasa sin verificar; el respaldo es la verificación en pull requests. Para tener el candado: `/stark:init` en ese clon.

Si el clon sí usa stark y el hook falta del todo en `.git/hooks/`, el siguiente sellado o verificación desde el plugin lo reinstala y lo dice en una línea (`le faltaba el candado pre-push: reinstalado en …`).

### "Tengo un proyecto de la versión 1 (instalada por clon)"

Hasta v1 la herramienta se clonaba o copiaba al disco del proyecto y se gitignoreaba. Con el plugin ya instalado, desde la raíz de tu proyecto:

1. Borra de tu disco lo que stark copió: `.claude/` (si solo contenía stark; si pusiste cosas tuyas ahí, borra solo `commands/stark-*.md`, `agents/`, `skills/` y `scripts/sello.py`), `templates/`, `docs/documentacion/`, `docs/features/README.md` y `LICENSE.stark`. Quita esas líneas de tu `.gitignore`. Si alguna vez se commitearon: `git rm -r --cached --ignore-unmatch` sobre las mismas rutas.
2. Los comandos cambian de nombre: `/stark-init` → `/stark:init`, y así los ocho (el `:` es el namespace del plugin).
3. Corre `/stark:init` una vez: reinstala el hook — `instalar-hook` reconoce el hook v1 y lo actualiza a la versión con copia autónoma, sin pelear.
4. Tus receipts, tags `stark-lote-*` y `docs/.stark/STARK.md` siguen válidos tal cual: el formato de los sellos no cambió.

### "El agente dice que una tarea quedó hecha, pero el código no funciona"

Es el modo de falla más común de SDD: los agentes que implementan son optimistas sobre su propio trabajo.

**Lo que stark ya hace por ti:**

- El agente no marca `[x]`: lo marcas tú.
- Antes de entregarte el lote, pasa su cambio por los criterios de `/stark:review`.
- Al sellar, la suite corre sobre ese commit y cada criterio del lote debe tener una prueba que lo nombre y pase. Con la suite en rojo, el lote no se sella.

**Lo que sigue siendo tuyo** — una prueba puede pasar sin verificar de verdad su criterio:

- Antes de marcar `[x]`, relee el "Criterio de hecho" de la tarea y compruébalo con el sistema corriendo.
- Verifica que se cumple el criterio EARS referenciado en el footer.
- Si el criterio de hecho era vago, el defecto está en el plan: corrígelo (se re-aprueba) en vez de aceptar la tarea.

Para casos críticos, considera además un subagente verificador independiente que revise el resultado con el objetivo opuesto: encontrar fallas, no completar.

### "El agente entró en loop preguntándome cosas que ya respondí"

Pasa cuando:

- Cerraste y reabriste Claude Code (perdió contexto de la sesión).
- La conversación se volvió muy larga (>50 turns) y el agente está perdiendo coherencia.

**Solución:**

1. Termina lo que estés haciendo con un buen estado del archivo (requirements.md guardado).
2. Abre conversación nueva.
3. Vuelve a correr el comando de la fase (por ejemplo `/stark:requirements`) y dile: "lee docs/requirements.md actual y continúa desde el Requirement N en adelante".

---

## Mantenimiento

### "El agente `analista-feature-mantenimiento` me dice que el feature requiere cambiar arquitectura"

Esto **NO** es un bug — es por diseño. El agente detectó que tu feature no se puede meter sin tocar arquitectura existente (ej. cambiar el stack, reemplazar un módulo entero, romper compatibilidad hacia atrás).

**Opciones:**

1. **Reescritura previa del módulo afectado:** salir del pipeline de mantenimiento, hacer un ciclo SDD completo de brownfield-rewrite para ese módulo, después volver a mantenimiento para el feature.
2. **Reducir el scope del feature:** limitar lo que el feature hace para evitar el cambio arquitectónico.
3. **Aceptar el cambio arquitectónico** y documentarlo con un ADR especial en el `design.md` delta marcado como alerta crítica.

El framework no decide por ti — **te obliga a hacer la decisión explícita.**

### "`requirements.md` de mantenimiento me quedó documentando todo el sistema en vez del delta"

Pasa cuando:

- El `intent.md` está demasiado vago y el agente intenta inferir todo del código.
- Falta el sustrato (`CLAUDE.md`, `BIG_PICTURE.md`) y el agente intenta reconstruirlo.

**Solución:**

1. Mejora el `intent.md`: agrega más contexto sobre **QUÉ específicamente** cambia y **QUÉ NO**.
2. Si falta sustrato, pausa y corre `onboarding` y `reglas-negocio` antes de continuar.
3. Vuelve a invocar al agente diciendo: "el scope es solo el delta — Surface of Contact ≤ N módulos, no documentar el sistema completo".

### "Las invariantes que detectó el agente son demasiado vagas"

Pasa cuando:

- El sustrato `REGLAS_DE_NEGOCIO.md` no existe o está incompleto.
- El código tiene comportamientos críticos sin tests que los documenten.

**Solución:**

- Pídele al agente que referencie código para cada invariante (`<!-- source: archivo:líneas -->`). Sin fuente, no es invariante.
- Si una invariante no se puede traducir a un test concreto, descártala — no era invariante real, era deseo.
- Si descubres comportamientos críticos sin test durante este análisis, ese gap se llena con tareas de Blindar en el `tasks.md`. Es valioso descubrirlo aquí, no en producción.

### "El `design` delta propone tocar cosas fuera de Surface of Contact"

El agente debería detectarlo en su Fase 5 (Validación de no-invasión), pero si se le escapó:

**Solución:**

- Vuelve al humano: ¿el componente extra **sí** se debería tocar (entonces actualizar Surface of Contact del requirements — válvula de retorno al analista) o **no** se debería tocar (entonces quitar del design)?
- **NO permitas que el design crezca silenciosamente.** Cada componente fuera de Surface of Contact es un riesgo no autorizado.

### "El `tasks.md` me ordenó por capas en vez de por riesgo"

En mantenimiento, `/stark:tasks <slug>` usa `descompositor-riesgo-mantenimiento`, que ordena por riesgo (Regression Shield → ... → No-Regression Validation). Si salió en formato de construcción (Setup → Data Model → ...), se usó el agente de construcción: casi siempre porque faltó el slug.

**Solución:**

1. Borra el `tasks.md` generado.
2. Vuelve a correr `/stark:tasks <slug>`, con el slug del feature.
3. Verifica que el plan arranca con el Regression Shield y cita las Invariantes del requirements.

### "El agente dice que una tarea de modificación quedó hecha, pero el módulo tiene tests rotos"

El agente rompió código existente. Es exactamente lo que mantenimiento debe prevenir, y el sello lo frena: con la suite del proyecto, el lote no se sella en rojo. Si llegó hasta ti es porque esos tests no están en la suite que corre el sello, o el lote aún no se sella.

- Antes de marcar `[x]` en cualquier tarea de Modificar, corre los tests del módulo modificado.
- Si el agente declara "tests pasan" sin haberlos corrido, no le creas. Verifica tú.
- Si descubres la regresión tarde, revierte el commit de esa tarea y vuelve a hacerla: probablemente faltaba un test de blindaje.
- Asegúrate de que la suite que le das al sello (`--tests`) incluya los tests de ese módulo.

### "Corrí No-Regression Validation y descubrí que una invariante se rompió"

**No cierres el feature.** Detente y diagnostica:

1. ¿Qué tarea(s) tocaron el módulo donde se rompió la invariante?
2. ¿Esas tareas tenían footer `_Invariants: I.X_` correctamente?
3. ¿Existía un test de blindaje (Blindar I.X) que debió detectar el problema antes? ¿pasó cuando se escribió?

**Si el test de blindaje sigue verde pero la invariante está rota** → el test estaba mal escrito. Corrige el test, después corrige el código.

**Si el test de blindaje está roto** → el código rompió lo que el blindaje protegía. Corrige el código.

El gate final está ahí para atrapar exactamente esto. Si saltó la alarma, hizo su trabajo. Ahora el tuyo es resolverlo antes de cerrar.
