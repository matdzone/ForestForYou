# ForestForYou frontend

React + Vite. Paleidimas ir projekto struktūra aprašyti [pagrindiniame README](../README.md).

| Komanda                | Paskirtis                     |
| ---------------------- | ----------------------------- |
| `npm run dev`          | Kūrimo serveris               |
| `npm run build`        | Gamybinė versija              |
| `npm test`             | Testai (Node test runner)     |
| `npm run lint`         | ESLint                        |
| `npm run format`       | Suformatuoti kodą su Prettier |
| `npm run format:check` | Patikrinti formatavimą        |

`src/features/map/lithuaniaBoundary.js` sugeneruojamas automatiškai:

```bash
node scripts/generateLithuaniaBoundary.cjs <geojson failas>
```
