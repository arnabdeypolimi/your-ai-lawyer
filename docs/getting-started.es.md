# Primeros pasos

De cero a una primera respuesta, una revisión de contrato y un cálculo. Unos 10 minutos con el índice
precompilado; unas 5 horas si construyes el índice tú.

_English version: [getting-started.md](getting-started.md)._

## 1. Qué necesitas

- macOS o Linux (Windows mediante WSL).
- [git](https://git-scm.com/downloads) y [uv](https://docs.astral.sh/uv/getting-started/installation/).
- [Claude Code](https://claude.com/claude-code), con sesión iniciada. No hace falta clave de API: los
  comandos se ejecutan dentro de Claude Code.
- Unos 10 GB libres para las leyes y el índice completo, y unos 15 GB mientras se descarga el índice
  precompilado (las partes comprimidas y el índice descomprimido coexisten).

## Un comando en lugar de los pasos 2 y 3

```bash
curl -fsSL https://arnabdeypolimi.github.io/your-ai-lawyer/install.sh | bash
```

Hace los pasos 2 y 3 por ti y te dice qué escribir después. Si quieres, [lee el script](install.sh) antes. O pide a tu propio Claude Code que lo haga:

```bash
claude "Instala Your AI Lawyer: clona https://github.com/arnabdeypolimi/your-ai-lawyer en ~/your-ai-lawyer y sigue su docs/getting-started.es.md"
```

## 2. Descarga el código y las leyes

```bash
git clone https://github.com/arnabdeypolimi/your-ai-lawyer.git
cd your-ai-lawyer
uv sync
git submodule update --init --recursive    # las leyes españolas, menos de 1 GB
```

## 3. Consigue el índice de búsqueda

**Rápido: descarga el índice precompilado** (cuando el repositorio tenga una versión publicada con él):

```bash
uv run python -m src.indexer.fetch
```

Descarga el índice de la última versión (en partes de menos de 2 GB), comprueba cada suma SHA-256 y
lo descomprime en `data/chroma/` y `knowledge/`. Si ya tienes un índice, se detiene; `--force` mueve antes el anterior a
`data/chroma.old-<fecha>`. Las notas compiladas que ya tengas se conservan; solo se añaden las que faltan, y el registro de compilación las incorpora para que `/compile` no las rehaga.

**Lento: constrúyelo tú.** Dentro de Claude Code ejecuta `/index`, o:

```bash
uv run python -m src.indexer.embed --country es --raw-only
```

Lee cada artículo de cada ley (unos 685.000 fragmentos), los convierte en vectores con un modelo
multilingüe local (se descarga una vez, unos 470 MB) y construye el índice de palabras clave. Tarda unas
cinco horas en la CPU de un portátil.

**Si vienes de una versión anterior.** Después de `git pull && uv sync`, reconstruye el índice de
palabras clave (unos 2 minutos):

```bash
uv run python -m src.indexer.embed --keyword-only
```

Un índice anterior a la v0.5.0 usa además el antiguo modelo de vectores solo en inglés, y `/index` se
niega a ampliarlo. Sustitúyelo por el precompilado (`uv run python -m src.indexer.fetch --force`) o
recalcúlalo (`uv run python -m src.indexer.embed --rebuild`, unas cinco horas).

## 4. Abre Claude Code y configúralo

```bash
claude
```

Dentro de Claude Code:

```
/setup es client
```

`es` hace que las respuestas sean en español (también `en`, `ca`, `fr`, `it`, `de`, `pt`). `client` pide
lenguaje llano: qué significa, qué hacer, cuándo acudir a un abogado. Usa `lawyer` para un registro
jurídico.

## 5. Haz una pregunta

```
/qa ¿Cuánto puede pedir el casero de fianza en un alquiler de vivienda?
```

La respuesta cita cada ley como `[BOE-A-1994-26003, Art. 36]`, con su estado, la fecha de
actualización y el enlace al texto oficial al final.

Jurisprudencia, buscada solo cuando la pides:

```
/caselaw ¿Vale un burofax que el inquilino no recoge?
```

Busca en las sentencias que ya añadiste y, si ninguna encaja, hace una búsqueda en el CENDOJ (la base
de datos del Poder Judicial), muestra los resultados y añade hasta tres sentencias que eliges. La
respuesta cita cada fundamento como `[STS 2462/2022, FJ 3]`. Añade `--arguments` a `/qa` para ver los
argumentos a favor y en contra. Las búsquedas necesitan un navegador sin ventana, que se instala una
vez (unos 100 MB):

```bash
uv sync --extra caselaw && uv run playwright install chromium
```

Si el CENDOJ rechaza una petición o pide un CAPTCHA, el comando se detiene y te da el enlace: descarga
el PDF en tu navegador y añádelo con `/caselaw add ~/Downloads/<archivo>.pdf`.

## 6. Revisa un contrato

Guarda los contratos fuera de la carpeta del repositorio, para que nunca acaben en un commit.

```
/review-contract ~/Downloads/contrato-alquiler.pdf
```

En un arrendamiento de vivienda español se aplican primero reglas fijas. Leen la renta, la fianza, la
duración, la fecha de firma y el tipo de arrendador, y los comprueban con la LAU:

![Reglas sobre un contrato de alquiler](img/rules.svg)

Después Claude revisa cada cláusula y escribe `contrato-alquiler.reviewed.pdf` junto al original:
resaltados rojos, naranjas y amarillos, cada uno con su comentario y su cita, y una nota de resumen en
la página 1. En modo `client` escribe también `contrato-alquiler.summary.md` en lenguaje llano.

Preguntas de seguimiento:

```
/contract-qa ~/Downloads/contrato-alquiler.pdf ¿Me tienen que devolver la fianza con intereses?
```

Un borrador de carta al arrendador sobre lo que encontró la revisión:

```
/draft-letter ~/Downloads/contrato-alquiler.pdf
```

Escribe `contrato-alquiler.letter.md` y `contrato-alquiler.letter.pdf` en el idioma del contrato
(castellano o catalán): cada cláusula discutida citada, el artículo con el que choca, lo que se pide,
una propuesta y una invitación a negociar con 30 días para responder. Solo se pueden reclamar los
hallazgos rojos y naranjas, y los nombres o fechas que el contrato no indica se dejan en blanco. Es un
borrador para que lo lea un abogado; el comando también indica cómo enviarla (burofax).

## 7. Calcula

```
/calc plazo de 5 días hábiles desde una notificación del 19 de diciembre de 2025
```

![La calculadora de plazos](img/calc-deadline.svg)

Cada resultado muestra la fórmula, los datos, los artículos y lo que hay que comprobar. La calculadora
de plazos solo conoce las fiestas nacionales: indica las de tu comunidad y tu municipio, o toma la fecha
como la más temprana posible.

## 8. Comprueba lo que obtienes

Lee [Para qué sirve y para qué no](../README.es.md#para-qué-sirve-y-para-qué-no) antes de fiarte de
una respuesta. En resumen: abre cada artículo citado, revisa el estado y la fecha de la ley, y cuenta
con un abogado para todo lo que importe.

## Si algo falla

| Mensaje | Qué hacer |
|---|---|
| `Index not found. Run /index first.` | Paso 3. |
| `legalize-es/... not found` | `git submodule update --init --recursive` |
| `Checksum mismatch` al descargar | Repite la descarga; quedó incompleta. |
| `No keyword index, so results are from vector search only` | `uv run python -m src.indexer.embed --keyword-only` |
| `The keyword index ... is incomplete or damaged` | `uv run python -m src.indexer.embed --keyword-only` |
| `... was built with the old English embedding model` | `uv run python -m src.indexer.fetch --force`, o `--rebuild` (paso 3). |
| `The contract changed since it was read` | Ejecuta `/review-contract` de nuevo. |
| Un PDF escaneado no da pasajes | Solo funcionan PDF con capa de texto; no hay OCR. |
