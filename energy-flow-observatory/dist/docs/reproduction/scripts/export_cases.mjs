import fs from 'node:fs'
import { fileURLToPath } from 'node:url'
import { solveScenario, buildProblem, maximumService, sensitivityCurve, countryEnvelopes } from '../dist/solver.js'

const data = JSON.parse(fs.readFileSync(fileURLToPath(new URL('../dist/data/energy-data.json', import.meta.url)), 'utf8'))
const cases = []
const defaults = { spareSupply: .1, linkExpansion: .25, routeMode: 'existing' }

function add(id, product, year, options, extras = {}) {
  const panel = extras.panel || data.products[product].panels[String(year)]
  const chosen = { ...defaults, ...options }
  const result = solveScenario(panel, chosen)
  const item = {
    id, product, year, options: chosen,
    ...(extras.panel ? { panel: extras.panel } : {}),
    result: { metrics: result.metrics, edges: result.edges, cut: result.cut, countries: result.countries }
  }
  if (extras.envelopes) item.envelopes = countryEnvelopes(panel, chosen)
  if (extras.curve) {
    item.curve = sensitivityCurve(panel, chosen, { steps: 20 })
    item.curve.directChecks = [0, .173, .5, .831, 1].map(q => {
      const changed = chosen.corridor
        ? { ...chosen, corridor: { ...chosen.corridor, cut: q } }
        : { ...chosen, shocks: chosen.shocks.map(s => ({ ...s, cut: q })) }
      const row = { severity: q }
      for (const routeMode of ['existing', 'complete']) {
        const problem = buildProblem(panel, { ...changed, routeMode })
        row[routeMode] = maximumService(problem).served
      }
      return row
    })
  }
  cases.push(item)
}

for (const mode of ['existing', 'complete']) {
  add(`lng-2025-us-half-${mode}`, 'lng', 2025, { routeMode: mode, shocks: [{ code: 842, cut: .5 }] }, { curve: true, envelopes: mode === 'existing' })
  add(`lng-2025-us-france-closed-${mode}`, 'lng', 2025, { routeMode: mode, corridor: { sourceCode: 842, targetCodes: [251], cut: 1 } })
  add(`lng-2025-us-qatar-${mode}`, 'lng', 2025, { routeMode: mode, shocks: [{ code: 842, cut: .5 }, { code: 634, cut: .25 }] }, { curve: mode === 'existing' })
  add(`crude-2021-russia-half-${mode}`, 'crude', 2021, { routeMode: mode, shocks: [{ code: 643, cut: .5 }] })
  add(`crude-2021-russia-europe-${mode}`, 'crude', 2021, { routeMode: mode, corridor: { sourceCode: 643, targetCodes: data.eu27UkCodes, cut: 1 } })
  add(`crude-2025-saudi-outage-${mode}`, 'crude', 2025, { routeMode: mode, shocks: [{ code: 682, cut: 1 }] })
  add(`lng-2021-russia-outage-${mode}`, 'lng', 2021, { routeMode: mode, shocks: [{ code: 643, cut: 1 }] })
}
add('lng-2025-us-outage', 'lng', 2025, { shocks: [{ code: 842, cut: 1 }] })

const lng = data.products.lng.panels['2025']
let zeroPair
for (let i = 0; i < lng.sources.length && !zeroPair; i++) {
  for (let j = 0; j < lng.targets.length; j++) {
    if (lng.sources[i].code !== lng.targets[j].code && lng.usable[i][j] && lng.baseline[i][j] === 0) {
      zeroPair = { sourceCode: lng.sources[i].code, targetCodes: [lng.targets[j].code], cut: 1 }
      break
    }
  }
}
if (!zeroPair) throw new Error('No known-zero bilateral pair was available for validation.')
for (const mode of ['existing', 'complete']) add(`lng-2025-known-zero-${mode}`, 'lng', 2025, { routeMode: mode, corridor: zeroPair })

let seed = 20261127
function random() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
  return seed / 4294967296
}
function toyPanel() {
  const baseline = Array.from({ length: 4 }, (_, i) => Array.from({ length: 5 }, (_, j) => i === j ? 0 : (random() < .35 ? 0 : 2 + 40 * random())))
  for (let j = 0; j < 5; j++) if (!baseline.some(row => row[j] > 0)) baseline[(j + 1) % 4][j] = 10
  return {
    product: 'toy', year: 0,
    sourceCodes: [1, 2, 3, 4], targetCodes: [1, 2, 3, 4, 5], baseline,
    usable: baseline.map(row => row.map(() => true))
  }
}
const toy = toyPanel()
add('toy-no-shock', 'toy', 0, { spareSupply: 0, linkExpansion: 0, shocks: [{ code: 1, cut: 0 }] }, { panel: toy, envelopes: true })
add('toy-joint-shock', 'toy', 0, { shocks: [{ code: 1, cut: .7 }, { code: 3, cut: .9 }] }, { panel: toy, curve: true, envelopes: true })
add('toy-complete-corridor', 'toy', 0, { routeMode: 'complete', corridor: { sourceCode: 2, targetCodes: [4, 5], cut: .6 } }, { panel: toy, curve: true, envelopes: true })
add('toy-all-supply-lost', 'toy', 0, { shocks: [1, 2, 3, 4].map(code => ({ code, cut: 1 })) }, { panel: toy, envelopes: true })

process.stdout.write(JSON.stringify({ schemaVersion: 1, seed: 20261127, cases }))
