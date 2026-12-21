# Academic Chat Assistant — Frontend

Interfaz web en React y Vite para el asistente académico especializado en lenguaje C.

## Requisitos

- **Node.js 22** recomendado (`.nvmrc`); mínimo declarado: 18.
- npm (incluido con Node).
- Backend disponible en `http://localhost:8000`.

## Instalación

Desde `frontend/`:

```sh
npm ci        # instalación reproducible desde package-lock.json
```

## Desarrollo local

Con el backend activo en el puerto `8000`:

```sh
npm run dev
```

Abre `http://127.0.0.1:5173/`. Vite redirige `/api` y `/health` al backend.

Por defecto el servidor de desarrollo escucha solo en loopback. Para exponerlo
deliberadamente a la red local (no recomendado en redes no confiables):

```sh
VITE_DEV_HOST=0.0.0.0 npm run dev
```

## Configuración opcional

Puedes copiar `.env.example` si necesitas apuntar el frontend a una API distinta:

```dotenv
VITE_API_BASE_URL=http://localhost:8000
```

Si se deja vacío, se usa el proxy local definido en `vite.config.js`.

## Compilación

```sh
npm run build
```

Los archivos finales se crean en `dist/`, una carpeta ignorada por Git.

## Pruebas y calidad

```sh
npm run test:run   # Vitest (52 pruebas)
npm run lint       # ESLint
```

## Características

- Conversación enfocada en lenguaje C
- Renderizado de encabezados, listas, código inline y bloques de código
- Tablas de Markdown con desplazamiento horizontal
- Indicador de carga y manejo de errores
- Persistencia local del historial
- Copiado de respuestas al portapapeles
- Enlaces sanitizados: solo `http`, `https`, `mailto`, anclas y rutas relativas
- Fuentes consultadas bajo cada respuesta, cuando el backend las envía
- Límite de 4000 caracteres, con contador a partir de 3200
- Tiempo límite de 30 s por petición
