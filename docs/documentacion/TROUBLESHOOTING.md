# Troubleshooting de stark

Soluciones a los problemas más comunes durante el uso de stark, agrupadas en generales (aplican a cualquier caso de uso) y específicas de mantenimiento. Para el camino feliz ve a [QUICKSTART.md](QUICKSTART.md); para el detalle exhaustivo, [REFERENCIA.md](REFERENCIA.md).

---

## General (todos los casos de uso)

### "Los subagentes no aparecen al ejecutar `/agents`"

**Posibles causas:**

- **Plugin no cargado:** en `/plugin` el plugin `stark` debe aparecer habilitado; si no, `/plugin install stark@iamgabstark` y reinicia la sesión. Los agentes del plugin se listan con su namespace (`stark:analista-entrevistas`).
- **Frontmatter roto:** abre cada `.md` de los agentes y verifica que el YAML al inicio (entre `---` y `---`) esté bien formado. Errores comunes: comillas mal cerradas, indentación inconsistente.
- **Nombres con mismatch:** el campo `name:` dentro del YAML debe coincidir con el nombre del archivo (sin la extensión `.md`). Si renombraste un archivo, también renombra el `name:`.
- **Versión de Claude Code muy vieja:** actualiza con `claude update`.

### "El agente no aplica las reglas del SKILL"

**Posibles causas:**

- Tu versión de Claude Code no soporta el campo `skills:` en subagents (feature relativamente reciente).
  - **Solución rápida:** edita el system prompt del subagente y agrega al inicio del cuerpo: `Antes de cualquier acción, lee ${CLAUDE_PLUGIN_ROOT}/skills/<nombre>/SKILL.md y aplica sus reglas estrictamente.`
- **Path incorrecto:** el SKILL debe estar en `skills/<nombre>/SKILL.md` del plugin (carpeta con el mismo nombre que el `name:` del SKILL).

### "El agente quiere inventar en lugar de preguntar"

Esto pasa cuando:

- El system prompt no se cargó bien (verifica el frontmatter del subagente).
- El modelo configurado es muy chico (los subagentes están en `model: opus` por defecto — si cambiaste a sonnet o haiku, vuelve a Opus).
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

### "git me bloquea el push (código sin sellar / working tree sucio)"

El hook pre-push revisa cada commit que llega a una rama protegida — `main`, `master` y la principal del remoto — y solo deja pasar código sellado (los pushes que solo tocan documentación pasan libres — aunque el candado de secretos sí los revisa, ver la entrada siguiente — y el candado se activa con el primer sello).

- Si es trabajo en curso que solo quieres respaldar o pasar por CI: empújalo a una rama de trabajo (cualquiera que no sea protegida) — ahí no se exige sello. Para cambiar cuáles son protegidas: `{"ramas_protegidas": ["main", "release/*"]}` en `docs/.stark/config.json` (`["*"]` = todas).
- Si empujas un lote validado: commitea o descarta los cambios pendientes (los archivos sin trackear no bloquean el push, sí el sellado), `sello.py sellar-lote <id>` (`<feature>-<n>` en mantenimiento; lo corre `/stark:build`, o tú con `python3 .git/hooks/stark-sello.py`), y empuja con `git push` — el tag viaja solo (`push.followTags`, lo activa `instalar-hook`); si lo desactivaste: `git push <remoto> <rama> refs/tags/stark-lote-<id>`.
- Si ya habías sellado y después cambiaste el commit (`git commit --amend`, `git rebase`, `git pull --rebase`): el sello vale para el commit exacto y no se mueve. Revalida y sella el commit actual con otro id (`sellar-lote <id>b`). Para traer lo del remoto sin perder el sello, integra con fusión (`git pull --no-rebase`): una fusión limpia no pide sello propio.
- Si el bloqueo te sorprende, esa sorpresa es el punto: algo cambió después de la validación. Revalida con el humano antes de entregar.
- `git push --no-verify` salta el candado — úsalo solo sabiendo que rompes la cadena de evidencia.

### "git me bloquea el push: 'posibles CREDENCIALES'"

Es el candado de secretos del mismo hook: escanea cada commit empujado — docs incluidos, ahí la exención de documentación no aplica — buscando tokens con formato de proveedor, private keys, credenciales asignadas (también con nombre compuesto como `DB_PASSWORD` o dentro de un JSON), claves en `.env` y archivos de configuración, URLs con usuario:clave y JWT. El aviso no muestra el valor: te da commit, archivo, línea y una huella.

1. Si es una credencial real: NO basta borrarla del archivo — git no olvida. Sácala del historial (reescribe los commits aún no empujados) y **rótala**: un secreto que tocó un commit se invalida y se genera uno nuevo, que vive en una variable de entorno.
2. Si es un falso positivo (ejemplo en docs, clave de desarrollo): añade `stark:no-secreto` como comentario en esa línea, o — si el archivo no admite comentarios o el commit ya está hecho — añade la huella del aviso a `docs/.stark/no-secretos.txt` (una por línea) y vuelve a empujar. Esa decisión es tuya: el agente no exime.
3. El candado corre siempre, haya sellos o no, se salta las rutas de tests en sus heurísticas y prioriza precisión sobre exhaustividad: para una auditoría profunda del historial usa una herramienta dedicada (p. ej. gitleaks).

### "Claude Code me pide confirmar cada sellado"

Es a propósito: sellar es tu firma, y el plugin no deja que el agente la ponga por ti. Un clic por gate — y a cambio ya no hace falta escribir "apruebo": invocar la fase siguiente y confirmar es todo. Lo mismo te pregunta si el agente intenta `git push --no-verify`, crear a mano un tag `stark-lote-*`, tocar `docs/.stark/` o eximir una línea del candado de secretos. Si no reconoces lo que vas a confirmar, no confirmes. En el modo que salta permisos no hay a quién preguntar: ahí el plugin lo niega y sellas tú desde la terminal (`python3 .git/hooks/stark-sello.py sellar-lote <id> --tests "<suite>"`).

### "sello dice que la identidad de git es la de un agente"

El sello queda a nombre de `git config user.name`, y en ese entorno (típico de sesiones en la nube) git está configurado con la identidad del agente. Dile a Claude tu nombre — lo pasará con `--por "Nombre Apellido"` — o configura tu identidad de git en ese clon.

### "El check `sellos` falla en mi pull request"

Es la verificación en el servidor (`.github/workflows/stark-sellos.yml`): el pull request trae código sin sellar o una posible credencial. Valida el lote, séllalo y empuja — el tag viaja con `git push` — o, si es una credencial, sigue la entrada de arriba. Si el plugin se actualizó y `sello.py` avisa que la copia de CI quedó atrás: `sello.py instalar-ci` y commitea.

### "La entrega del esqueleto dice NO VERIFICADO, o que la plataforma no negocia el intercambio poscuántico"

**NO VERIFICADO** significa que no hubo con qué comprobarlo — un `openssl` anterior a 3.5, por ejemplo, no conoce el grupo `X25519MLKEM768` —: stark no lo da por hecho. Compruébalo con un cliente actual o deja el pendiente a la vista.

**No lo negocia** no es un fallo del lote: el design ya lo dejó escrito como riesgo aceptado mientras la plataforma no lo ofrezca. Si el dato lo amerita, cambia de plataforma o pon delante un proxy que sí lo negocie (protege el tramo entre el usuario y ese proxy). El resto del cifrado — TLS, cifrado en reposo, hash de contraseñas — no depende de esto.

### "Ya tenía un hook pre-push propio y stark no quiere instalarse"

`instalar-hook` se rehúsa a pisar un hook ajeno o uno de stark editado a mano (a propósito; uno de stark de otra versión, el v1 incluido, sí lo actualiza solo). Intégralo a mano: copia `sello.py` del plugin junto a tu hook como `stark-sello.py` y agrega al final de tu hook la línea `python3 "$(dirname "$0")/stark-sello.py" verificar-push --remoto "$1" --url "$2" || exit 1`.

### "El agente marca una tarea como `[x]` pero el código no funciona"

Esto es el modo de falla más común de SDD. Causas:

- La tarea no tenía "Criterio de hecho" suficientemente concreto.
- El agente se auto-validó optimista (los agentes implementadores siempre son optimistas sobre su trabajo).

**Mitigación:**

- Antes de marcar `[x]`, corre tú los tests específicos de la tarea.
- Verifica manualmente que se cumple el criterio EARS referenciado en el footer.
- Si vas a aceptar `[x]` solo por la declaración del agente, mínimo lee el diff completo del código que generó.

**Solución estructural:** corre `/stark:review` sobre el diff de la tarea (revisa contra los Principios: sobre-ingeniería + seguridad) antes de marcar `[x]`. Para casos críticos, considera además un subagente verificador independiente que revise el output con goal opuesto: encontrar fallas, no completar.

### "El agente entró en loop preguntándome cosas que ya respondí"

Pasa cuando:

- Cerraste y reabriste Claude Code (perdió contexto de la sesión).
- La conversación se volvió muy larga (>50 turns) y el agente está perdiendo coherencia.

**Solución:**

1. Termina lo que estés haciendo con un buen estado del archivo (requirements.md guardado).
2. Abre conversación nueva.
3. Invoca al subagente diciéndole: "lee docs/requirements.md actual y continúa desde el Requirement N en adelante".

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

El agente correcto para mantenimiento es `descompositor-riesgo-mantenimiento`, **NO** `descompositor-tareas`. Si invocaste el equivocado, el output sale en formato de construcción (Setup → Data Model → ...) en vez de riesgo (Regression Shield → ... → No-Regression Validation).

**Solución:**

1. Borra el `tasks.md` generado.
2. Vuelve a invocar con `descompositor-riesgo-mantenimiento`.
3. Verifica que el agente detecta el contexto de mantenimiento (lee Surface of Contact + Invariantes del requirements).

### "Tarea de modificación marca `[x]` pero el módulo modificado tiene tests rotos"

Esto significa que el agente codificador rompió código existente sin que tú lo notaras. Es exactamente lo que mantenimiento debe prevenir.

**Solución estructural:**

- Antes de marcar `[x]` en cualquier tarea de Modificar, siempre ejecuta los tests del módulo modificado.
- Si el agente declara "tests pasan" sin haberlos corrido, no le creas. Verifica tú.
- Si descubres regresión tarde, revierte el commit de esa tarea y vuelve a hacerla con más cuidado (probablemente faltaba un test de blindaje que no se escribió).

### "Corrí No-Regression Validation y descubrí que una invariante se rompió"

**No cierres el feature.** Detente y diagnostica:

1. ¿Qué tarea(s) tocaron el módulo donde se rompió la invariante?
2. ¿Esas tareas tenían footer `_Invariants: I.X_` correctamente?
3. ¿Existía un test de blindaje (Blindar I.X) que debió detectar el problema antes? ¿pasó cuando se escribió?

**Si el test de blindaje sigue verde pero la invariante está rota** → el test estaba mal escrito. Corrige el test, después corrige el código.

**Si el test de blindaje está roto** → el código rompió lo que el blindaje protegía. Corrige el código.

El gate final está ahí para atrapar exactamente esto. Si saltó la alarma, hizo su trabajo. Ahora el tuyo es resolverlo antes de cerrar.
