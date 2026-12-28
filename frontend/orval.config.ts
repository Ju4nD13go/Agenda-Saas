import { defineConfig } from 'orval'

// npm run api: turns the backend's description of the API (backend/openapi.yaml) into typed
// functions, one per endpoint, in src/api/generated/. Never edit those files by hand: change
// the backend, regenerate openapi.yaml, then run npm run api. CI checks they are up to date.
export default defineConfig({
  agenda: {
    input: {
      target: '../backend/openapi.yaml',
      // Signing in, renewing and signing out stay in services/session.js: they handle the
      // session cookie and the token, so there must be only one way to call them.
      filters: {
        mode: 'exclude',
        operationIds: ['auth_token_create', 'auth_token_refresh_create', 'auth_logout_create'],
      },
    },
    output: {
      mode: 'tags-split', // one file per part of the API: users, businesses, appointments…
      target: 'src/api/generated/endpoints.ts',
      schemas: 'src/api/generated/model',
      client: 'axios-functions',
      clean: true,
      urlEncodeParameters: true, // a token with "/" or "?" can't change which endpoint is called
      override: {
        mutator: { path: 'src/api/http.ts', name: 'http' },
      },
    },
  },
})
