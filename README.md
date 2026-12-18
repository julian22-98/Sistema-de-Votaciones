# API Sistema de Votaciones

API RESTful para gestionar votantes, candidatos y votos, con estadísticas de resultados.

**Stack:** Python 3.11+ · FastAPI · SQLAlchemy 2 · SQLite (por defecto) / PostgreSQL · JWT (opcional) · pytest

## Estructura

```
app/
├── main.py            # App FastAPI y registro de routers
├── config.py          # Configuración por variables de entorno
├── database.py        # Engine, sesión y Base de SQLAlchemy
├── models.py          # Voter, Candidate, Vote
├── schemas.py         # Esquemas Pydantic (validación y respuestas)
├── auth.py            # JWT (extra opcional)
├── pagination.py      # Helper de paginación
└── routers/           # voters, candidates, votes, auth
tests/test_api.py      # 14 tests de integración
```

## Ejecutar localmente

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

- API: http://localhost:8000
- **Swagger UI (documentación interactiva):** http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

Por defecto usa SQLite (`voting.db`, se crea sola). No requiere configuración.

### Con Docker + PostgreSQL

```bash
docker compose up --build
```

Levanta la API en el puerto 8000 y una base PostgreSQL.

### Variables de entorno

| Variable | Por defecto | Descripción |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./voting.db` | Ej: `postgresql+psycopg2://user:pass@localhost:5432/voting` |
| `AUTH_ENABLED` | `false` | `true` protege todos los endpoints con JWT |
| `JWT_SECRET` | (dev) | **Cámbialo en producción** |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | `admin` / `admin123` | Credenciales para `/auth/login` |
| `JWT_EXPIRE_MINUTES` | `60` | Vigencia del token |

### Tests

```bash
pytest -q
```

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/voters` | Registrar votante |
| GET | `/voters` | Listar (filtros `name`, `email`, `has_voted`; paginación `page`, `page_size`) |
| GET | `/voters/{id}` | Detalle |
| DELETE | `/voters/{id}` | Eliminar |
| POST | `/candidates` | Registrar candidato |
| GET | `/candidates` | Listar (filtros `name`, `party`; paginación) |
| GET | `/candidates/{id}` | Detalle |
| DELETE | `/candidates/{id}` | Eliminar |
| POST | `/votes` | Emitir voto (`voter_id`, `candidate_id`) |
| GET | `/votes` | Todos los votos |
| GET | `/votes/statistics` | Estadísticas |
| POST | `/auth/login` | Obtener JWT (extra) |

### Códigos de respuesta

`201` creado · `204` eliminado · `404` no encontrado · `409` conflicto (duplicado / ya votó / regla de negocio) · `422` datos inválidos · `401` sin token o inválido (solo con `AUTH_ENABLED=true`).

## Reglas de negocio y decisiones

- **Un votante no puede ser candidato y viceversa:** como `Candidate` no tiene email, la comparación se hace por **nombre** (sin distinguir mayúsculas/minúsculas). Responde `409`.
- **Un solo voto por votante:** se valida en la API y además con restricción `UNIQUE(voter_id)` en la tabla `votes`, por lo que es seguro incluso con peticiones concurrentes.
- **Voto atómico:** crear el `Vote`, marcar `has_voted = true` e incrementar `votes` del candidato ocurren en **una sola transacción** (el incremento es `votes = votes + 1` en la BD).
- **Estadísticas:** se calculan desde la tabla `votes` (fuente de verdad). Incluyen total de votos y porcentaje por candidato (ordenados de mayor a menor), total de votantes que han votado, votantes registrados y % de participación.
- **Eliminación protegida:** no se puede borrar un votante que ya votó ni un candidato con votos (`409`), para no alterar resultados ya emitidos.
- Emails se normalizan a minúsculas; nombres se recortan y no pueden ser vacíos.

## Ejemplos de uso (curl)

```bash
# Registrar candidatos
curl -X POST localhost:8000/candidates -H 'Content-Type: application/json' \
  -d '{"name":"Carlos Pérez","party":"Partido Azul"}'
curl -X POST localhost:8000/candidates -H 'Content-Type: application/json' \
  -d '{"name":"Laura Díaz","party":"Partido Verde"}'

# Registrar votantes
curl -X POST localhost:8000/voters -H 'Content-Type: application/json' \
  -d '{"name":"Ana Gómez","email":"ana@example.com"}'

# Listar con filtros y paginación
curl 'localhost:8000/voters?has_voted=false&page=1&page_size=10'
curl 'localhost:8000/candidates?party=verde'

# Detalle y eliminación
curl localhost:8000/voters/1
curl -X DELETE localhost:8000/voters/1

# Emitir un voto
curl -X POST localhost:8000/votes -H 'Content-Type: application/json' \
  -d '{"voter_id":1,"candidate_id":1}'

# Intentar votar otra vez -> 409
curl -X POST localhost:8000/votes -H 'Content-Type: application/json' \
  -d '{"voter_id":1,"candidate_id":2}'
# {"detail":"El votante ya emitió su voto"}

# Ver todos los votos y estadísticas
curl localhost:8000/votes
curl localhost:8000/votes/statistics
```

### Con autenticación JWT (`AUTH_ENABLED=true`)

```bash
TOKEN=$(curl -s -X POST localhost:8000/auth/login -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

curl localhost:8000/voters -H "Authorization: Bearer $TOKEN"
```

En Swagger usa el botón **Authorize** e ingresa el token.

## Estadísticas generadas

Resultado real de `GET /votes/statistics` con 2 candidatos, 5 votantes registrados y 3 votos emitidos:

```json
{
  "total_votes": 3,
  "total_voters_who_voted": 3,
  "total_registered_voters": 5,
  "participation_percentage": 60.0,
  "candidates": [
    { "candidate_id": 1, "name": "Carlos Pérez", "party": "Partido Azul",  "votes": 2, "percentage": 66.67 },
    { "candidate_id": 2, "name": "Laura Díaz",   "party": "Partido Verde", "votes": 1, "percentage": 33.33 }
  ]
}
```

> Para añadir una captura de pantalla: abre http://localhost:8000/docs → `GET /votes/statistics` → *Try it out* → *Execute*, y guarda la imagen en `docs/estadisticas.png`.
