<div align="center">

<img src="docs/logo.svg?v=2" alt="Your AI Lawyer" width="420"/>

</div>

<div align="center">

[English](README.md) · **Español**

[![Licencia: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-blue)](https://www.python.org/downloads/)
[![uv](https://img.shields.io/badge/gestionado%20con-uv-blueviolet)](https://github.com/astral-sh/uv)
[![Claude Code](https://img.shields.io/badge/interfaz-Claude%20Code-orange)](https://claude.ai/code)
[![Web](https://img.shields.io/badge/web-arnabdey.co%2Fyour--ai--lawyer-red)](https://www.arnabdey.co/your-ai-lawyer/es/)

Una base de conocimiento jurídico que cita el texto original de verdad.

**Web: [www.arnabdey.co/your-ai-lawyer/es](https://www.arnabdey.co/your-ai-lawyer/es/)** · [Documentación](https://www.arnabdey.co/your-ai-lawyer/es/documentation/)

[Comandos Slash](#comandos-slash) • [Revisión de Contratos](#revisión-de-contratos) • [Arquitectura](#arquitectura) • [Añadir Países](#añadir-un-nuevo-país) • [Seguimiento](#seguimiento) • [Issues](https://github.com/arnabdeypolimi/your-ai-lawyer/issues)

</div>

---

Las leyes oficiales de cada país viven en submódulos de git. Claude Code las lee, escribe un resumen y un grafo de wikilinks en `knowledge/`, y un índice ChromaDB local te permite buscar o preguntar con citas al artículo real. Sin clave de API aparte: el trabajo del modelo pasa por tu sesión de Claude Code, y los embeddings y el índice de búsqueda se quedan en tu máquina.

España está lista (12 000+ leyes del BOE). 27 países más están a un `git submodule add` de distancia.

<div align="center">

![Grafo de Obsidian con las leyes de Cataluña compiladas y sus nodos de concepto](docs/knowledge-graph.png)

*Las primeras 10 leyes de Cataluña en la vista de grafo de Obsidian. Los nodos `BOE-A-*` son leyes; los más pequeños son páginas de conceptos compartidas a las que enlazan.*

</div>

---


## Qué obtienes

- Ejecutas `/compile es-ct --limit 10` y Claude lee diez leyes de Cataluña, escribe resúmenes, extrae conceptos y construye los wikilinks.
- El resultado es una bóveda válida de Obsidian. Ábrela en Obsidian y ahí tienes el grafo.
- Dos colecciones ChromaDB: una para los resúmenes compilados, otra para fragmentos de artículos originales. Las consultas buscan en ambas.
- `/qa` responde en prosa con citas del tipo `[BOE-A-XXXX-XXXXX, Art. N]`. Puedes saltar al texto original.
- `/review-contract lease.pdf` revisa un contrato contra las leyes indexadas y te devuelve una copia con las cláusulas conflictivas resaltadas y citadas. `/contract-qa` responde después a tus preguntas sobre él.
- `/draft-letter lease.pdf` convierte esa revisión en un borrador de carta del inquilino al arrendador: cada cláusula citada, la norma con la que choca, lo que se pide y una propuesta para negociar.
- Al recompilar se omiten los archivos que no han cambiado (comprobación por hash md5). Cada ejecución queda registrada.
- `/lint` detecta huérfanos, wikilinks rotos y notas sin rastrear.

### Qué se ejecuta dónde

- **Se queda en tu máquina:** las leyes originales, las notas compiladas, los embeddings (un modelo ONNX multilingüe local, descargado una vez de Hugging Face), el índice ChromaDB y el índice de palabras clave. No hay servidor, cuenta, telemetría ni analítica; la telemetría anónima de ChromaDB está desactivada en el código (`src/store.py`).
- **Va a Anthropic a través de Claude Code:** el texto legal que lee `/compile`, tus consultas de `/qa` y `/search` junto con los pasajes que recuperan, y el texto de cualquier contrato que pases a `/review-contract` o `/contract-qa`. Se aplican las condiciones de datos de tu cuenta de Claude Code.
- **Va al CENDOJ (poderjudicial.es), solo cuando buscas jurisprudencia:** las palabras y filtros de tu búsqueda y la resolución que pides. Si no, no se envía nada.

Si quieres buscar sin ningún modelo de por medio, ejecútalo directamente: `uv run python -m src.query.search "derecho a la vivienda" --country es`.

### Para qué sirve y para qué no

**Sirve para:** encontrar las leyes y artículos españoles sobre una cuestión, una primera revisión de un contrato (sobre todo un arrendamiento de vivienda) para saber qué cláusulas mirar, y los cálculos habituales que las acompañan (intereses de la fianza, actualización de renta, indemnización por despido, plazos).

**No sirve para:** asesorar sobre tu caso concreto, presentar nada ante un juzgado o una administración sin revisión de un abogado, una base completa de jurisprudencia (las sentencias se buscan en el CENDOJ pregunta a pregunta, tres como máximo) ni leyes que no estén en el índice. No conoce los hechos que no le cuentes, y un contrato sin resaltados no es un contrato correcto.

**Cómo comprobar una respuesta.** La Abogacía Española pide tratar la IA como una función auxiliar bajo supervisión humana, contrastar siempre sus resultados con fuentes jurídicas fiables antes de usarlos y mantener toda la responsabilidad sobre el trabajo ([circular del CGAE, abril de 2026](https://www.abogacia.es/actualidad/noticias/la-abogacia-espanola-advierte-de-los-riesgos-de-usar-la-ia-generativa-en-textos-profesionales/); [decálogo del CGAE, mayo de 2026](https://www.abogacia.es/actualidad/noticias/la-abogacia-espanola-lanza-un-decalogo-sobre-el-uso-etico-de-la-ia-en-la-practica-juridica/)). Con esta herramienta:

1. Abre cada ley citada con su enlace oficial y lee el artículo. Comprueba que dice lo que afirma la respuesta.
2. Revisa el estado y la fecha de actualización de cada ley. Una ley derogada o un texto consolidado antiguo puede no valer hoy.
3. Revisa la normativa autonómica cuando los hechos estén ligados a una comunidad; puede no estar en el índice.
4. En un cálculo, comprueba cada dato y las advertencias de «Check:», y rehaz cualquier cifra que vayas a presentar.
5. Anota cuándo y para qué usaste la herramienta, e informa a tu cliente cuando hayan intervenido herramientas automatizadas.

---

## Inicio Rápido

**Con un comando** (macOS, Linux, WSL). Comprueba git, uv y Claude Code, clona en `~/your-ai-lawyer`, descarga las leyes y las dependencias, y el índice ya hecho cuando esté publicado ([lee el script](docs/install.sh)):

```bash
curl -fsSL https://arnabdeypolimi.github.io/your-ai-lawyer/install.sh | bash
```

O deja que tu propio Claude Code lo instale, pidiendo permiso antes de cada paso:

```bash
claude "Instala Your AI Lawyer: clona https://github.com/arnabdeypolimi/your-ai-lawyer en ~/your-ai-lawyer y sigue su docs/getting-started.es.md"
```

¿Primera vez? [docs/getting-started.es.md](docs/getting-started.es.md) lo explica paso a paso, incluida la descarga de un índice precompilado en lugar de construirlo (`uv run python -m src.indexer.fetch`).

### Instalación

```bash
git clone --recurse-submodules https://github.com/arnabdeypolimi/your-ai-lawyer.git
cd your-ai-lawyer
uv sync
```

Requiere [uv](https://github.com/astral-sh/uv) y [Claude Code](https://claude.ai/code).

### Abrir en Claude Code

```bash
claude .
```

### Elige un idioma (una sola vez)

```bash
/setup            # interactivo
/setup es         # directo
```

De serie: `en`, `es`, `ca`, `fr`, `it`, `de`, `pt`. Cualquier otro código BCP-47 también funciona, simplemente se pasa al modelo tal cual.

La elección se guarda en `.claude/settings.json` como `env.OUTPUT_LANGUAGE`. Los nuevos `/compile` y las respuestas de `/qa` lo recogen al momento. Las notas ya compiladas se quedan en el idioma en el que se escribieron — es a propósito. Cambia el ajuste, ejecuta `/compile <jurisdicción> --force` y las reescribes.

`/setup` también pregunta quién lee las respuestas (`/setup es client` fija ambas cosas):

- `lawyer` (por defecto): registro jurídico, citas en línea.
- `client`: lenguaje llano para personas sin formación jurídica. `/qa` y `/contract-qa` responden con una respuesta breve, qué significa para ti, qué puedes hacer, cuándo acudir a un abogado y las fuentes al final. `/review-contract` añade una línea «In plain words» a cada hallazgo y escribe `lease.summary.md` junto al contrato.

Se guarda como `env.YAL_AUDIENCE` (`uv run python -m src.config set_audience client`).

### Compilar algunas leyes

Empieza pequeño. Cataluña con límite 10 es una buena prueba:

```bash
/compile es-ct --limit 10
```

Luego subes. Solo las constitucionales son unos 50 archivos; toda España son 12k+ y querrás ejecutarlo en lotes de varios cientos:

```bash
/compile es --rank constitucion
/compile es
```

### Construir el índice de búsqueda

```bash
/index
/index --country es --compiled-only
```

### Pregúntale algo

```bash
/qa ¿Cuáles son los derechos de vivienda de los inquilinos en España?
/qa ¿Tiene Cataluña sus propias leyes de protección de datos?
/search derecho a la educación --country es --n 10
```

### Revisar un contrato

```bash
/review-contract ~/Downloads/lease.pdf
/contract-qa ~/Downloads/lease.pdf ¿Puede el arrendador quedarse con toda la fianza?
```

Obtienes `lease.reviewed.pdf` junto al original, con las cláusulas que chocan con una ley de la base de conocimiento resaltadas y un comentario en cada una que cita la ley. El archivo original nunca se modifica.

Necesita el índice del paso anterior y solo funciona con PDF con texto. [Revisión de Contratos](#revisión-de-contratos) explica qué significan los colores y qué no detecta. Esto no es asesoramiento jurídico.

### Comprobación rápida

```bash
/lint
/lint --jurisdiction es-ct
/lint --broken-links
```

---

## Comandos Slash

| Comando | Descripción |
|---------|-------------|
| `/setup [<código-idioma>] [lawyer\|client]` | Selecciona idioma de salida y público (lenguaje llano para no juristas) |
| `/compile <jurisdicción> [--limit N] [--rank R] [--force]` | Compila leyes originales en el grafo de conocimiento |
| `/index [--country X] [--compiled-only] [--raw-only] [--keyword-only] [--rebuild]` | Construye / actualiza el índice vectorial (ChromaDB, vectores multilingües locales) y el índice de palabras clave BM25 |
| `/search <consulta> [--country X] [--rank R] [--n N]` | Búsqueda por palabras clave (BM25) y vectorial, combinadas por fusión de rangos, sobre artículos y notas compiladas |
| `/qa <pregunta>` | Respuesta RAG con citas en línea |
| `/lint [--jurisdiction X] [--broken-links]` | Revisión de salud de la base de conocimiento |
| `/review-contract <pdf> [--country X] [--force]` | Revisa un contrato en PDF contra las leyes; devuelve una copia resaltada |
| `/contract-qa <pdf> <pregunta>` | Preguntas de seguimiento sobre un contrato ya revisado |
| `/draft-letter <pdf> [--findings 1,3] [--ca]` | Redacta el borrador de carta del inquilino al arrendador a partir de un contrato revisado (castellano o catalán) |
| `/caselaw <pregunta>` | Jurisprudencia: busca en las resoluciones que has añadido y, si no basta, hace una búsqueda en el CENDOJ, añade hasta 3 resoluciones y responde citando cada fundamento como `[ROJ, FJ N]` (requiere el extra `caselaw`, ver abajo) |
| `/qa <pregunta> --arguments` | Argumentos a favor y en contra, con lo que han decidido los tribunales |
| `/calc <petición>` | Calculadoras: devolución de fianza con intereses, actualización de renta, interés legal, plazos (orientativo, a comprobar), indemnización por despido. Muestra fórmula, datos y artículos ([fuentes](docs/rules/calc.md)) |

Códigos regionales de España: `es` para nacional, más `es-ct`, `es-md`, `es-an`, `es-pv`, `es-ga`, `es-vc`, `es-ib`, `es-ar`, `es-cn`, `es-cl`, `es-cm`, `es-cb`, `es-as`, `es-ri`, `es-nc`, `es-mc` para las 17 comunidades autónomas.

---

## Revisión de Contratos

```bash
/review-contract ~/Downloads/lease.pdf                 # revisarlo
/review-contract ~/Downloads/lease.pdf --country es    # indicar qué país rige el contrato
/review-contract ~/Downloads/lease.pdf --force         # rehacer una revisión existente
/contract-qa ~/Downloads/lease.pdf ¿Puede el arrendador quedarse con toda la fianza?
```

Claude lee el contrato cláusula a cláusula, busca en el índice la ley aplicable a cada punto, lee el artículo y anota dónde chocan.

En un arrendamiento de vivienda español se aplican además **reglas fijas**: fianza y garantías adicionales (art. 36 LAU), gastos de gestión inmobiliaria (art. 20.1), pago anticipado de más de una mensualidad (art. 17.2), renuncia a la prórroga obligatoria (arts. 6 y 9), penalizaciones por desistimiento (art. 11) y actualizaciones de renta por encima del IPC (art. 18). Cada regla lee los datos que necesita (renta, fianza, duración, fecha de firma, tipo de arrendador) y aplica la redacción de la ley vigente en la fecha de firma. Si falta un dato, la regla aparece como «no aplicada» en lugar de suponerlo. Los hallazgos de las reglas llevan la marca `rule-based check` en su comentario. Los umbrales y sus fuentes en el BOE están en [`docs/rules/lau.md`](docs/rules/lau.md).

### Qué recibes

| Archivo | Contenido |
|---------|-----------|
| `lease.reviewed.pdf` | Una copia del contrato con un resaltado por hallazgo. Cada resaltado lleva un comentario: el problema, la explicación y la cita. En la esquina superior derecha de la página 1 va adjunta una nota de resumen, que se ve como un pequeño cuadrado azul |
| `lease.review/findings.json` | La revisión en sí: hallazgos, términos que faltan y temas que la base de conocimiento no cubre |
| `lease.review/passages.txt` | El contrato dividido en pasajes numerados, a los que se refieren los hallazgos y `/contract-qa` (`[¶14, p.2]`) |
| `lease.summary.md` | Solo en modo `client`: resumen en lenguaje llano (qué se encontró, qué hacer, cuándo acudir a un abogado). Ignorado por git |
| `lease.review/rules.json` | Los datos que leyeron las reglas fijas y sus hallazgos (como referencia; el PDF los recalcula) |
| `lease.letter.md`, `lease.letter.pdf` | Tras `/draft-letter`: el borrador de carta al arrendador, como texto editable y como PDF. Ignorados por git |

### Qué significan los colores

| Color | Confianza | Significado |
|-------|-----------|-------------|
| Rojo | alta (`high`) | La cláusula contradice un artículo concreto tal como está escrito. Siempre cita ese artículo |
| Naranja | media (`medium`) | Probablemente choca, pero depende de hechos o de una interpretación que el contrato no resuelve, o la ley puede no estar ya en vigor |
| Amarillo | baja (`low`) | Merece una segunda lectura; la ley encontrada solo guarda una relación lejana |

Cada comentario empieza además por `[HIGH]`, `[MEDIUM]` o `[LOW]`, así que el color nunca es la única señal.

### Qué lo mantiene honesto

- **Las citas se comprueban antes de escribir el PDF.** La ley citada tiene que estar en el índice, y el artículo citado tiene que existir en el texto de esa ley. Una referencia inventada detiene la ejecución.
- **Sin conjeturas.** Un tema para el que la base de conocimiento no tiene ley aparece como «no cubierto» en la nota de resumen. Una revisión sin hallazgos lo dice, y advierte de que la ausencia de resaltados no significa que el contrato sea correcto.
- **Nada se omite en silencio.** Las páginas que no se pudieron leer y los pasajes que no se revisaron aparecen en la nota de resumen.
- **Tu contrato nunca se modifica.** Si el archivo cambia después de una revisión, los hallazgos antiguos se descartan y la siguiente ejecución empieza de nuevo.

### Redactar una carta al arrendador

```
/draft-letter ~/Downloads/lease.pdf
```

Después de una revisión, escribe `lease.letter.md` y `lease.letter.pdf`: una carta del inquilino al arrendador o a la empresa que alquila, en el idioma del contrato (castellano o catalán). Sigue la forma en que los abogados redactan un requerimiento previo en España: remitente y destinatario, el contrato, hechos numerados, y después cada cláusula discutida citada con el motivo, el fundamento legal y lo que se pide, una propuesta concreta y una invitación a negociar con 30 días para responder. Desde abril de 2025 una demanda civil solo se admite tras un intento de negociación (Ley Orgánica 1/2025), y un simple requerimiento con amenaza de demanda no lo es, así que la herramienta rechaza una carta sin propuesta.

Qué la mantiene honesta:

- Cada reclamación es un hallazgo de la revisión. Los hallazgos en amarillo (`low`) no se pueden reclamar.
- El texto de la cláusula y las citas se copian de la revisión, y las leyes se nombran por su título oficial. Un artículo o una sentencia que aparezca en cualquier otra parte del texto tiene que estar citado en ese hallazgo.
- Los nombres, documentos, direcciones y fechas que el contrato no indica se dejan en blanco para rellenar; nunca se inventan.

Es un borrador para que lo lea un abogado, no una carta lista para enviar. El comando también indica cómo enviarla (burofax con certificación de texto y acuse de recibo) y los plazos que siguen. Fuentes y reglas: [`docs/rules/letter.md`](docs/rules/letter.md).

### Límites

- **Solo conoce las leyes que tengas en el índice.** Un contrato con pocos resaltados no es necesariamente un contrato correcto; revisa la lista de temas no cubiertos.
- **Los hallazgos en rojo necesitan las leyes originales.** Las citas a artículos se comprueban contra los archivos de ley en `legalize-<país>/`. Si solo están indexadas las notas compiladas, los hallazgos se quedan en naranja.
- **Solo PDF con texto.** Las páginas escaneadas y las giradas se omiten. No hay OCR.
- **Las etiquetas de la herramienta están en inglés** (`[HIGH]`, los encabezados del resumen). El texto de la revisión sigue el idioma de `/setup`; los hallazgos de las reglas fijas solo están en inglés o español.
- **`*.review/` y `*.reviewed.pdf` están en `.gitignore`; el contrato no.** Guarda los contratos fuera de este repositorio, o fuera de tus commits.

---

## Arquitectura

```
your-ai-lawyer/
├── legalize-es/              # Leyes originales de España (submódulo git, 12K+ archivos)
├── knowledge/                # Bóveda Obsidian compilada
│   ├── laws/es/              # Un .md por ley: resumen, disposiciones, wikilinks
│   ├── concepts/             # Archivos de índice de conceptos con backlinks
│   └── jurisdictions/        # Notas de resumen por país
├── data/
│   ├── index.json            # Estado de compilación por ley
│   ├── compile.log           # Historial de ejecuciones (NDJSON)
│   ├── manifest.json         # Hashes MD5 para detección de cambios
│   └── chroma/               # Almacén vectorial ChromaDB (gitignored)
└── src/
    ├── compiler/             # parser, extractor, batch, tracker, lint
    ├── contract/             # Revisión de contratos: extrae pasajes, valida hallazgos, anota el PDF
    ├── indexer/              # pipeline de embeddings ChromaDB
    └── query/                # búsqueda por palabras clave + vectorial, fusión de rangos
```

### Pipeline de compilación

```
legalize-<país>/
  markdown original + YAML frontmatter
          │
          ▼  /compile (Claude Code lee y escribe directamente)
          │   list_files.py  →  lista archivos que necesitan compilación
          │   tracker.py     →  registra resultado en index.json + compile.log
          │
knowledge/laws/<país>/
  notas compiladas con [[wikilinks]]
          │
          ▼  /index (embeddings ONNX multilingües locales — sin clave API)
          │
data/chroma/ + data/bm25/
  colecciones compiled + raw_chunks, índice BM25 sobre ambas
          │
          ▼  /qa o /search
  citas: [BOE-A-XXXX-XXXXX, Art. N]
```

### Pipeline de revisión de contratos

```
lease.pdf
          │
          ▼  src/contract/extract.py (sin modelo)
          │
lease.review/passages.txt
  pasajes numerados + posición de cada palabra
          │
          ▼  /review-contract (Claude Code lee y escribe directamente)
          │   search.py      →  encuentra el texto legal para cada cláusula
          │   legalize-*/    →  el artículo se lee completo antes de valorar
          │
lease.review/findings.json
          │
          ▼  src/contract/annotate.py (sin modelo)
          │   comprueba cada cita contra el índice y el texto de la ley
          │
lease.reviewed.pdf
  resaltados + comentarios + nota de resumen
```

### Cómo se ve una nota compilada

Cada `knowledge/laws/es/<identifier>.md` empieza con frontmatter YAML:

```yaml
---
identifier: BOE-A-1978-31229
title: "Constitución Española"
country: es
jurisdiction: es
rank: constitucion
status: in_force
compiled_at: 2026-04-21
---
```

Después un resumen, las disposiciones clave (en bullets), referencias cruzadas como wikilinks, las relaciones de supersedes/implements si aplica, las etiquetas de concepto, y una ruta de vuelta al archivo original. `knowledge/` es una bóveda válida de Obsidian — apunta Obsidian ahí y el grafo aparece.

---

## Búsqueda de jurisprudencia (versión preliminar)

Las resoluciones se buscan en el CENDOJ, la base de datos pública del Poder Judicial, solo cuando lo pides: una búsqueda o una resolución cada vez. No hay corpus ni descarga masiva (el aviso legal del CENDOJ prohíbe ambas). Una resolución descargada se guarda en `data/cases/` (ignorado por git) y no se vuelve a descargar.

El CENDOJ rechaza clientes que no son navegadores, así que la búsqueda usa un Chromium sin interfaz. Es una instalación opcional:

```bash
uv sync --extra caselaw && uv run playwright install chromium   # unos 100 MB
uv run python -m src.caselaw.cendoj search "fianza arrendamiento" --court ts-civil --from 2020-01-01 --n 5
uv run python -m src.caselaw.cendoj fetch "STS 6063/2025"
uv run python -m src.caselaw.cases add "STS 6063/2025"          # analiza y añade a la biblioteca local
uv run python -m src.caselaw.cases search "devolución de la fianza" --n 5
uv run python -m src.caselaw.cases show "STS 6063/2025" --fj 3
```

`/caselaw` y `/qa --arguments` lo hacen por ti. Cada resolución añadida se divide en sus fundamentos de derecho numerados (FJ 1 = PRIMERO, FJ 2 = SEGUNDO…), las leyes que cita se enlazan con las leyes indexadas, y se puede buscar en un índice local aparte en `data/cases/chroma` que nunca se incluye en el índice precompilado. Una resolución solo se cita después de leer su fundamento en la biblioteca, y `/review-contract` acepta citas `{"judgment": "<ROJ>", "fj": N}` solo de resoluciones que estén en ella. También puedes añadir un PDF que hayas descargado tú del CENDOJ: `uv run python -m src.caselaw.cases add ~/Downloads/STS_6063_2025.pdf`.

Entre dos peticiones pasan al menos 3 segundos y una búsqueda devuelve como mucho 10 resultados. Si el CENDOJ rechaza una petición o muestra un CAPTCHA, la búsqueda se detiene y muestra el enlace para abrirlo en tu navegador; nunca intenta saltarse ninguno de los dos.

---

## Seguimiento

Tres archivos en `data/` rastrean el estado de compilación:

| Archivo | Contenido |
|---------|-----------|
| `manifest.json` | `{ ruta_original: hash_md5 }` — omite archivos sin cambios al recompilar |
| `index.json` | Registro por ley: `status`, `compiled_at`, `note_path`, `error` |
| `compile.log` | Historial NDJSON: marca temporal, jurisdicción, conteos, IDs con error |

Consulta el estado directamente:

```bash
uv run python -m src.compiler.tracker status
uv run python -m src.compiler.tracker status --jurisdiction es-ct
uv run python -m src.compiler.tracker log --n 20
```

---

## Añadir un Nuevo País

Toda la legislación en bruto viene de [legalize-dev](https://github.com/legalize-dev) — un repo por país, Markdown + frontmatter YAML, mantenido por esa organización.

Sustituye `XX` por un código de país de la tabla de abajo y ejecuta:

```bash
git submodule add https://github.com/legalize-dev/legalize-XX.git legalize-XX
git submodule update --init legalize-XX
claude .
/compile XX --limit 20
/index --country XX
/qa ¿Cuáles son los derechos laborales en Francia?
```

Con los grandes (EE. UU. tiene 60k+ secciones, Portugal 109k+ normas) no intentes compilar todo de golpe. Hazlo en lotes por rango legal y mira el tracker de vez en cuando:

```bash
/compile us --rank statute --limit 50
/compile pt --rank lei --limit 50
uv run python -m src.compiler.tracker status --jurisdiction us
```

---

## Países Disponibles

28 países. Eliges uno, lo añades como submódulo, compilas. España es el único ya conectado en este repo — el resto está a un `git submodule add` de distancia.

| País | Código | Submódulo | Leyes | Fuente |
|------|--------|-----------|-------|--------|
| 🇦🇩 Andorra | `ad` | `legalize-ad` | — | BOPA |
| 🇦🇷 Argentina | `ar` | `legalize-ar` | — | Infoleg |
| 🇦🇹 Austria | `at` | `legalize-at` | — | RIS |
| 🇧🇪 Bélgica | `be` | `legalize-be` | — | Justel |
| 🇨🇱 Chile | `cl` | `legalize-cl` | — | BCN / Ley Chile |
| 🇨🇿 República Checa | `cz` | `legalize-cz` | — | ⚠️ En desarrollo |
| 🇩🇰 Dinamarca | `dk` | `legalize-dk` | — | retsinformation.dk |
| 🇪🇪 Estonia | `ee` | `legalize-ee` | — | Riigi Teataja |
| 🇫🇮 Finlandia | `fi` | `legalize-fi` | — | Finlex |
| 🇫🇷 Francia | `fr` | `legalize-fr` | — | Légifrance |
| 🇩🇪 Alemania | `de` | `legalize-de` | — | gesetze-im-internet.de |
| 🇬🇷 Grecia | `gr` | `legalize-gr` | — | ΦΕΚ Α' |
| 🇮🇪 Irlanda | `ie` | `legalize-ie` | — | legislation.ie |
| 🇮🇹 Italia | `it` | `legalize-it` | — | Normattiva |
| 🇰🇷 Corea del Sur | `kr` | `legalize-kr` | — | 국가법령정보센터 |
| 🇱🇻 Letonia | `lv` | `legalize-lv` | — | likumi.lv |
| 🇱🇹 Lituania | `lt` | `legalize-lt` | — | TAR / data.gov.lt |
| 🇱🇺 Luxemburgo | `lu` | `legalize-lu` | — | legilux.lu |
| 🇳🇱 Países Bajos | `nl` | `legalize-nl` | — | Basis Wetten Bestand |
| 🇳🇴 Noruega | `no` | `legalize-no` | — | Lovdata (NLOD 2.0) |
| 🇵🇱 Polonia | `pl` | `legalize-pl` | — | Sejm / Dziennik Ustaw |
| 🇵🇹 Portugal | `pt` | `legalize-pt` | 109K+ | Diário da República |
| 🇸🇰 Eslovaquia | `sk` | `legalize-sk` | — | Slov-Lex |
| 🇪🇸 España | `es` | `legalize-es` ✅ | 12K+ | BOE |
| 🇸🇪 Suecia | `se` | `legalize-se` | — | riksdagen.se |
| 🇺🇦 Ucrania | `ua` | `legalize-ua` | — | Verkhovna Rada |
| 🇬🇧 Reino Unido | `gb` | — | — | Próximamente |
| 🇺🇸 Estados Unidos | `us` | `legalize-us` | 60K+ | US Code |
| 🇺🇾 Uruguay | `uy` | `legalize-uy` | — | IMPO |

✅ = ya añadido como submódulo · ⚠️ = en desarrollo activo, la estructura puede cambiar

---

## Contribuir

Primero issue, luego PR. Lo más útil ahora mismo: añadir un submódulo de un país nuevo, afinar los prompts de compilación, mejorar el linter, o escribir un extractor más fino para un rango legal concreto.

## Agradecimientos

Sin [legalize-dev](https://github.com/legalize-dev) nada de esto funciona. Ellos son quienes scrapean, limpian y versionan las publicaciones oficiales del gobierno a Markdown; este repo solo compila un grafo encima. Cada submódulo de país se mantiene allá bajo su propia licencia.

## Condiciones de Uso

Esto no es asesoramiento legal. No soy abogado. Los resúmenes compilados, las respuestas de Q&A y las revisiones de contratos los genera un modelo de lenguaje a partir de fuentes gubernamentales públicas, que pueden estar desactualizadas o incompletas, y el modelo se puede equivocar. Si estás tomando una decisión que importa, habla con un abogado de verdad y verifícalo contra la fuente original a la que apuntan las citas.

Al usar esto aceptas que:
- Los mantenedores no son responsables de lo que salga mal
- Las leyes cambian. Las notas compiladas son una foto fija, no el estado actual
- Los textos legales tienen sus propias condiciones de reutilización (ver Licencia). Si los redistribuyes o montas algo comercial encima, cumplirlas es cosa tuya

## Licencia

MIT para el código: úsalo, modifícalo y distribúyelo, con fines comerciales o no.

Esa licencia no cubre los textos legales. Viven en los submódulos de legalize-dev, cada uno con sus propias condiciones. El de España (`legalize-es`) sigue las condiciones de reutilización del BOE, que exigen citar la fuente. Revisa el `LICENSE` del submódulo antes de reutilizar el texto. Las notas compiladas en `knowledge/` derivan de esos textos; cada una conserva su enlace `source`.
