# Web de Turnos Inteligentes (F8)

Next.js 16 (App Router) + Tailwind 4 + shadcn/ui + react-leaflet. Ver `docs/fases/F8-plataforma.md` y D-07.

El navegador solo habla con este servidor; las llamadas a la API salen del servidor de Next
(`src/lib/api.ts`, `import "server-only"`) con el JWT guardado en la cookie httpOnly `sesion`.

| Qué | Comando |
|---|---|
| Con todo el proyecto | `docker compose up --build` → http://localhost:3000 |
| Desarrollo (con la API en :8000) | `npm ci` → `npm run dev` |
| Revisar | `npm run lint` y `npm run build` (el build valida los tipos contra la API) |
| Regenerar tipos de la API | `npm run api:tipos` con la API levantada (actualiza `src/lib/api-tipos.ts`; hacer commit) |

Variables: `API_URL` (por defecto `http://localhost:8000`; en el compose `http://api:8000`) y
`COOKIE_SEGURA=1` si se sirve por HTTPS.
