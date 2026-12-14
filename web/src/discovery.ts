export type Target = 'emoji' | 'exclamation' | 'custom' | 'style'
export type Pair = {
  prompt: string
  before: string
  after: string
  beforeCount: number
  afterCount: number
  beforeAffinity?: number | null
  afterAffinity?: number | null
  beforeCut: boolean
  afterCut: boolean
}
export type Edit = { layer: number; channel: number; scale: number; delta?: number[] }
export type Patch = { format: string; sha256: string; revision: string; edits: Edit[] }
export type Changes = { identical: number; symbolsOnly: number; other: number }
export type Report = {
  textChanges?: Changes
  target: Target
  live?: boolean
  patch: Patch
  examples: Pair[]
  checks: (Pair & { expected: string })[]
  contrastPairs: number
  goal?: string
  opening?: string
  settings: { maxNewTokens: number }
  mode?: 'distribution' | 'length'
  ranking: { layer: number; channel: number }[]
}
export type Reports = Record<Target, Report | null>
export type Step =
  'load' | 'reference' | 'contrast' | 'ablation' | 'calibration' | 'continuation' | 'generate' | 'checks'
export type Progress = { step: Step; n: number; total: number }
export async function post(url: string, data: object) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!res.ok) throw Error(String(res.status))
  return res
}

export async function discover(
  target: Target,
  progress: (p: Progress) => void,
  goal?: string,
): Promise<Report> {
  const response = await post('/api/search', { target, goal })
  return readReport<Report>(response, progress)
}

export async function readReport<T>(response: Response, progress: (p: Progress) => void): Promise<T> {
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader()
  let text = ''
  try {
    while (true) {
      const segment = await reader.read()
      if (segment.done) break
      text += segment.value
      let i
      while ((i = text.indexOf('\n')) !== -1) {
        const msg = JSON.parse(text.slice(0, i))
        text = text.slice(i + 1)
        if (msg.error) throw Error(msg.error)
        if (msg.report) return msg.report
        progress(msg)
      }
    }
    throw Error('interrupted')
  } finally {
    reader.releaseLock()
  }
}

export function saveFile(body: string, filename: string, type = 'application/json') {
  const url = URL.createObjectURL(new Blob([body], { type }))
  const link = document.createElement('a')
  link.download = filename
  link.href = url
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 2000)
}
