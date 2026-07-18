import { spawn } from 'node:child_process'
import { mkdtemp } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const chromePath = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const targetUrl = process.env.SMOKE_URL ?? 'http://127.0.0.1:5173/'
const debugPort = 9224
const profilePath = await mkdtemp(join(tmpdir(), 'posthog-impact-smoke-'))

const browser = spawn(chromePath, [
  '--headless=new',
  '--disable-gpu',
  '--disable-background-networking',
  '--no-first-run',
  `--remote-debugging-port=${debugPort}`,
  '--remote-allow-origins=*',
  `--user-data-dir=${profilePath}`,
  '--window-size=1440,900',
  targetUrl,
], { stdio: 'ignore' })

const delay = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds))

async function getPageTarget() {
  for (let attempt = 0; attempt < 40; attempt += 1) {
    try {
      const targets = await fetch(`http://127.0.0.1:${debugPort}/json/list`).then((response) => response.json())
      const page = targets.find((target) => target.type === 'page' && target.url.startsWith('http'))
      if (page) return page
    } catch {
      // Chrome is still starting.
    }
    await delay(100)
  }
  throw new Error('Chrome DevTools target did not become ready')
}

function createClient(webSocketUrl) {
  const socket = new WebSocket(webSocketUrl)
  let nextId = 1
  const pending = new Map()

  socket.addEventListener('message', (event) => {
    const message = JSON.parse(event.data)
    if (!message.id || !pending.has(message.id)) return
    const { resolve, reject } = pending.get(message.id)
    pending.delete(message.id)
    if (message.error) reject(new Error(message.error.message))
    else resolve(message.result)
  })

  const ready = new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true })
    socket.addEventListener('error', reject, { once: true })
  })

  return {
    ready,
    send(method, params = {}) {
      const id = nextId
      nextId += 1
      return new Promise((resolve, reject) => {
        pending.set(id, { resolve, reject })
        socket.send(JSON.stringify({ id, method, params }))
      })
    },
    close() {
      socket.close()
    },
  }
}

async function evaluate(client, expression) {
  const response = await client.send('Runtime.evaluate', {
    expression,
    awaitPromise: true,
    returnByValue: true,
  })
  if (response.exceptionDetails) throw new Error(response.exceptionDetails.text)
  return response.result.value
}

async function assert(label, expression) {
  const value = await evaluate(client, expression)
  if (!value) throw new Error(`Failed: ${label}`)
  console.log(`PASS ${label}`)
}

async function waitFor(client, expression) {
  for (let attempt = 0; attempt < 40; attempt += 1) {
    if (await evaluate(client, expression)) return
    await delay(100)
  }
  throw new Error(`Timed out waiting for: ${expression}`)
}

let client
try {
  const target = await getPageTarget()
  client = createClient(target.webSocketDebuggerUrl)
  await client.ready
  await client.send('Runtime.enable')
  await client.send('Page.enable')
  await waitFor(client, 'Boolean(document.querySelector("#page-title"))')

  await assert('page has meaningful content', 'document.body.innerText.trim().length > 300')
  await assert('no Vite error overlay', '!document.querySelector("vite-error-overlay, .vite-error-overlay")')
  await assert('Inter Variable is the active UI font', 'getComputedStyle(document.body).fontFamily.includes("Inter Variable")')
  await assert('base UI type is 14px', 'getComputedStyle(document.body).fontSize === "14px"')
  await assert('five ranking rows render', 'document.querySelectorAll(".ranking-row").length === 5')

  await evaluate(client, 'document.querySelectorAll(".ranking-row")[4].click()')
  await delay(120)
  await assert('rank 5 selection updates detail panel', 'document.querySelector("#detail-heading")?.textContent === "Matheus Batista"')

  await evaluate(client, 'document.querySelectorAll(".nav-item")[1].click()')
  await delay(80)
  await assert('method dialog opens', 'document.querySelector("#method-title")?.textContent === "How the ranking works"')
  await evaluate(client, 'document.querySelector(".icon-button").click()')

  await evaluate(client, 'document.querySelectorAll(".nav-item")[2].click()')
  await delay(80)
  await assert('data audit dialog opens', 'document.querySelector("#audit-title")?.textContent === "Complete 90-day snapshot"')

  console.log('Browser smoke test complete')
} finally {
  client?.close()
  browser.kill('SIGTERM')
}
