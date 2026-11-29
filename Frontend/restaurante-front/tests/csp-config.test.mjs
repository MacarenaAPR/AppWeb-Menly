import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const read = (relativePath) => readFile(new URL(relativePath, import.meta.url), 'utf8')
const headerValue = (config) => (
  config.headers[0].headers.find(({ key }) => key === 'Content-Security-Policy')?.value
)
const directive = (policy, name) => (
  policy.split(';').map((item) => item.trim()).find((item) => item.startsWith(`${name} `))
)

test('el panel usa recursos tipograficos locales y no contiene scripts inline', async () => {
  const [html, main, appCss] = await Promise.all([
    read('../index.html'),
    read('../src/main.jsx'),
    read('../src/App.css'),
  ])

  assert.doesNotMatch(html, /fonts\.googleapis\.com|cdnjs\.cloudflare\.com/)
  assert.doesNotMatch(html, /<script(?![^>]*\bsrc=)[^>]*>/i)
  for (const weight of [100, 400, 500, 600, 700]) {
    assert.match(main, new RegExp(`@fontsource/inter/${weight}\\.css`))
  }
  assert.match(main, /@fortawesome\/fontawesome-free\/css\/all\.min\.css/)
  assert.match(appCss, /font-family:\s*Inter, Arial, sans-serif/)
})

test('la CSP del panel autoriza GA sin permitir scripts inline o eval', async () => {
  const [configText, analytics] = await Promise.all([
    read('../vercel.json'),
    read('../src/analytics.js'),
  ])
  const config = JSON.parse(configText)
  const policy = headerValue(config)
  const scripts = directive(policy, 'script-src')
  const scriptElements = directive(policy, 'script-src-elem')

  assert.equal(scripts, "script-src 'self'")
  assert.equal(scriptElements, "script-src-elem 'self' https://www.googletagmanager.com")
  assert.match(policy, /script-src-attr 'none'/)
  assert.doesNotMatch(scripts, /'unsafe-inline'|'unsafe-eval'/)
  assert.match(directive(policy, 'connect-src'), /https:\/\/www\.google-analytics\.com/)
  assert.match(directive(policy, 'connect-src'), /https:\/\/region1\.google-analytics\.com/)
  assert.match(analytics, /gtag\("consent", "default", consentState\(false\)\)/)
  assert.match(analytics, /globalPrivacyControl|doNotTrack/)
  assert.doesNotMatch(analytics, /innerHTML|document\.write/)
})

test('la tienda conserva las fuentes de themes y sirve Font Awesome localmente', async () => {
  const [html, main, configText, rootConfigText] = await Promise.all([
    read('../../restaurante-landings/index.html'),
    read('../../restaurante-landings/src/main.jsx'),
    read('../../restaurante-landings/vercel.json'),
    read('../../../vercel.json'),
  ])
  const policy = headerValue(JSON.parse(configText))
  const rootPolicy = headerValue(JSON.parse(rootConfigText))

  assert.match(html, /https:\/\/fonts\.googleapis\.com/)
  assert.doesNotMatch(html, /cdnjs\.cloudflare\.com/)
  assert.doesNotMatch(html, /<script(?![^>]*\bsrc=)[^>]*>/i)
  assert.match(main, /@fortawesome\/fontawesome-free\/css\/all\.min\.css/)
  for (const weight of [100, 400, 500, 600, 700]) {
    assert.match(main, new RegExp(`@fontsource/inter/${weight}\\.css`))
  }
  for (const checkedPolicy of [policy, rootPolicy]) {
    assert.match(directive(checkedPolicy, 'style-src'), /https:\/\/fonts\.googleapis\.com/)
    assert.match(directive(checkedPolicy, 'font-src'), /https:\/\/fonts\.gstatic\.com/)
    assert.doesNotMatch(checkedPolicy, /cdnjs\.cloudflare\.com/)
    assert.doesNotMatch(directive(checkedPolicy, 'script-src'), /'unsafe-inline'|'unsafe-eval'/)
  }
})
