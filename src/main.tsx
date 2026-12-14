import { createRoot } from 'react-dom/client'
import { useEffect, useMemo, useRef, useState } from 'react'
import {
  ArrowRight,
  Box,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  Download,
  Focus,
  Globe2,
  Info,
  LoaderCircle,
  Maximize,
  Minimize,
  Minus,
  Plus,
  RotateCcw,
  ScanSearch,
  Settings2,
  SlidersHorizontal,
  Smile,
  MessageSquareText,
  X,
  FileJson,
  ArrowUpRight,
  CornerDownLeft,
} from 'lucide-react'
import {
  discover,
  post,
  saveFile,
  type Target,
  type Reports,
  type Report,
  type Pair,
  type Progress,
  type Step,
} from './discovery'
import '@fontsource-variable/inter/index.css'
import './style.css'
import { createScene, defaults, type Model, type View } from './scene'

type Lang = 'ru' | 'en'
type Tr = (ru: string, en: string) => string

const fmt = (n: number) => n.toLocaleString('ru-RU')
function Logo() {
  return (
    <div className="logo">
      <svg
        width="37"
        height="36"
        viewBox="0 0 38 36"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.7"
        strokeLinecap="round"
      >
        <path d="M3 27 15.6 5q2.5-4 5 0L34 28M9 29l8-14q1-2 2.2 0L27 29M15.5 29l2.7-5 2.7 5" />
        <circle cx="30" cy="21" r="3.5" fill="currentColor" stroke="#101419" strokeWidth="1.5" />
      </svg>
      Axon
    </div>
  )
}
function WeightChart({ values, t }: { values: number[]; t: Tr }) {
  const [index, setIndex] = useState<number>()
  const max = Math.max(...values),
    min = Math.min(...values)
  const span = Math.max(Math.abs(min), Math.abs(max), 0.001)
  const bars = useMemo(
    () =>
      Array.from({ length: 96 }, (_, i) => {
        const part = values.slice(
          Math.floor((i * values.length) / 96),
          Math.floor(((i + 1) * values.length) / 96),
        )
        return [Math.max(0, ...part), Math.min(0, ...part)]
      }),
    [values],
  )
  if (!values.length) return <div className="chart" />
  return (
    <>
      <div
        className="chart"
        onMouseLeave={() => setIndex(undefined)}
        onMouseMove={(e) => {
          const box = e.currentTarget.getBoundingClientRect()
          setIndex(Math.max(0, Math.min(95, Math.floor(((e.clientX - box.left) * 96) / box.width))))
        }}
      >
        <svg viewBox="0 0 288 84" preserveAspectRatio="none" width="100%" height="100%">
          {[12, 42, 72].map((y) => (
            <path
              key={y}
              d={'M0 ' + y + 'h288'}
              stroke="#313943"
              strokeDasharray={y === 42 ? 'none' : '3 4'}
            />
          ))}
          {bars.map(([a, b], i) => (
            <g key={i} opacity={index === undefined || index === i ? 1 : 0.45}>
              <path
                stroke="#63e8ad"
                strokeWidth="1.75"
                d={'M' + (3 * i + 1) + ' 42v' + (-39 * a) / span}
              />
              <path
                stroke="#729dd7"
                strokeWidth="1.75"
                d={'M' + (3 * i + 1) + ' 42v' + (-39 * b) / span}
              />
            </g>
          ))}
        </svg>
        {index !== undefined && (
          <output>
            {t('Диапазон', 'Range')} {bars[index][1].toFixed(4)} … {bars[index][0].toFixed(4)}
          </output>
        )}
      </div>
      <div className="stats">
        {[
          [t('Мин.', 'Min'), min],
          [t('Макс.', 'Max'), max],
          ['L₂', Math.hypot(...values)],
        ].map(([label, v]) => (
          <div key={label}>
            {label}
            <b>{Number(v).toFixed(4)}</b>
          </div>
        ))}
      </div>
    </>
  )
}

function Answers({ row, t }: { row: Pair; t: Tr }) {
  return (
    <>
      <div className="question">{row.prompt}</div>
      <div className="answers">
        {(['before', 'after'] as const).map((side) => (
          <div key={side} className={side}>
            <h4>
              <i />
              {side === 'before' ? t('До изменения', 'Original') : t('После изменения', 'Patched')}
              {'beforeAffinity' in row && (
                <span className="token-count">
                  {side === 'before' ? row.beforeCount : row.afterCount} {t('ток.', 'tokens')}{' '}
                  {(side === 'before' ? row.beforeCut : row.afterCut) && t('· лимит', '· limit')}
                </span>
              )}
            </h4>
            <div className="answer">
              {row[side] || t('Пустой ответ', 'Empty output')}
              {(side === 'before' ? row.beforeCut : row.afterCut) && (
                <small>{t('Лимит токенов', 'Token limit')}</small>
              )}
            </div>
          </div>
        ))}
      </div>
    </>
  )
}

function correct(r: Report, side: 'before' | 'after') {
  return r.checks.filter((row) => row[side].trim().toLowerCase() === row.expected.toLowerCase()).length
}

function Details({
  r,
  t,
  inspect,
  width,
}: {
  r: Report
  t: Tr
  inspect: (id: number) => void
  width: number
}) {
  return (
    <>
      <p>
        {r.target === 'style'
          ? r.mode === 'length'
            ? t(
                'По инструкции модель дала более короткие ответы. Axon нашёл каналы, активные в конце мысли, и проверил, при какой правке модель завершает ответы раньше. Оба ответа получены без инструкции.',
                'The instruction produced shorter reference replies. Axon tested edits to channels active at sentence boundaries. Both displayed answers omit the instruction.',
              )
            : t(
                'Axon сравнил предсказания с инструкцией и без неё в начале, внутри и в конце предложений. Он проверил изменения выходных весов в каждом слое. Для оценки готовых ответов исходная модель сравнила вероятность их токенов с инструкцией и без неё. Высокая оценка не гарантирует нужного тона или точности.',
                'Axon compares predictions with and without the instruction at openings, within sentences and at boundaries. It tests weight changes in each layer. The base model scores each full reply by comparing token likelihoods with and without the instruction. Higher scores cannot establish tone or accuracy.',
              )
          : r.goal
            ? t(
                'Axon сравнил начала ответов с инструкцией и без неё. Он проверил по каналу из каждого слоя и подобрал правку весов. Если ответы часто начинаются с одного слова, Axon также проверяет его продолжение. Оба показанных ответа получены без инструкции.',
                'Axon compared openings with and without the instruction and tested a channel from each layer. When many guided replies start with the same word, it also checks later pieces of that word. Both displayed replies omit the instruction.',
              )
            : t(
                'Axon сравнил активации на ' +
                  r.contrastPairs +
                  ' парах запросов с противоположными инструкциями. Затем по очереди отключил ' +
                  r.ranking.length +
                  ' кандидатов и проверил группы на других фразах.',
                'Axon compared ' +
                  r.contrastPairs +
                  ' pairs with opposite instructions, disabled ' +
                  r.ranking.length +
                  ' candidates individually and tested groups on separate prompts.',
              )}
      </p>
      <p>
        {t(
          'В патч вошли выходные веса этих каналов. Нажмите на строку, чтобы увидеть исходные значения.',
          'The patch changes the output weights of these channels. Select a row to inspect the original values.',
        )}
      </p>
      {r.patch.edits.map((e) => (
        <button
          key={e.layer + '-' + e.channel}
          className="model-line pick"
          onClick={() => inspect(e.layer * width + e.channel)}
        >
          MLP {e.layer} · #{e.channel}{' '}
          <b>{e.delta ? t('Сдвиг весов', 'Additive edit') : '× ' + e.scale}</b>
          <ChevronRight size={14} />
        </button>
      ))}
      <div className="model-line">
        {t('Контрольные вопросы', 'Control accuracy')}
        <b>
          {correct(r, 'before')}/{r.checks.length} → {correct(r, 'after')}/{r.checks.length}
        </b>
      </div>
      <div className="model-line">
        {t('Ответы с тем же текстом', 'Identical replies')}
        <b>
          {r.examples.filter((x) => x.before === x.after).length}/{r.examples.length}
        </b>
      </div>
      <div className="model-line">
        {t('Пары с обрезанным ответом', 'Pairs hitting the token limit')}
        <b>
          {r.examples.filter((x) => x.afterCut || x.beforeCut).length}/{r.examples.length}
        </b>
      </div>
      <p>
        {t(
          'Жадная генерация, лимит ' +
            r.settings.maxNewTokens +
            ' новых токенов. Изменения могут затронуть смысл и точность. Результат относится только к этим вопросам.',
          'Greedy decoding with up to ' +
            r.settings.maxNewTokens +
            ' new tokens. Edits can affect meaning and accuracy. Results apply only to these questions.',
        )}
      </p>
      <button
        className="outline"
        onClick={() => saveFile(JSON.stringify(r, null, 2), r.target + '.report.json')}
      >
        <FileJson size={17} />
        {t('Скачать полный отчёт', 'Download full report')}
      </button>
    </>
  )
}

function App({ data, model: m, saved }: { data: Float32Array; model: Model; saved: Reports }) {
  const [lang, setLang] = useState<Lang>(localStorage.axonLang === 'en' ? 'en' : 'ru')
  const t: Tr = (r, e) => (lang === 'ru' ? r : e)
  const [panel, setPanel] = useState<
    'view' | 'langs' | 'model' | 'help' | 'detail' | 'weights' | 'answer' | null
  >(null)
  const [full, setFull] = useState(false)
  const [view, setView] = useState<View>(defaults)
  const [zoom, setZoom] = useState(100)
  const [reports, setReports] = useState(saved)
  const [target, setTarget] = useState<Target>(m.bundled ? 'emoji' : 'style')
  const [goals, setGoals] = useState({
    style: saved.style?.goal ?? '',
    custom: saved.custom?.goal ?? '',
  })
  const goal = target === 'custom' ? goals.custom : goals.style
  function setGoal(value: string) {
    setGoals({ ...goals, [target === 'custom' ? 'custom' : 'style']: value })
    setError('')
  }
  const [prefix, setPrefix] = useState(saved.custom?.opening ?? '')
  const [preset, setPreset] = useState<Target>('emoji')
  const [prompt, setPrompt] = useState('')
  const [custom, setCustom] = useState<Pair>()
  const [index, setIndex] = useState(0)
  const [progress, setProgress] = useState<Progress>()
  const [comparing, setComparing] = useState(false)
  const [error, setError] = useState('')
  const [focus, setFocus] = useState(0)
  const [weights, setWeights] = useState<number[]>([])
  const [failed, setFailed] = useState(false)
  const [glError, setGlError] = useState(false)
  const viewport = useRef<HTMLDivElement>(null)
  const dock = useRef<HTMLElement>(null)
  const scene = useRef<ReturnType<typeof createScene> | null>(null)
  const style = target === 'style'
  const free = target === 'custom' || style
  const r = reports[target]
  const draft = free && !!r && goal.trim() !== r.goal
  const body = r ? JSON.stringify(r.patch, null, 2) + '\n' : ''
  const bytes = new TextEncoder().encode(body).length
  const size = bytes >= 1024 ? (bytes / 1024).toFixed(1) + t(' КиБ', ' KiB') : bytes + t(' Б', ' B')
  function choose(value: Target) {
    setTarget(value)
    if (value !== 'custom' && value !== 'style') setPreset(value)
    setIndex(0)
    setCustom(undefined)
    setError('')
    scene.current?.home()
  }
  const busy = !!progress || comparing
  const channel = focus % m.width,
    layer = Math.floor(focus / m.width)
  function inspect(id: number) {
    setFocus(id)
    setPanel('weights')
  }
  const toggle = (key: 'view' | 'langs') => setPanel((p) => (p === key ? null : key))
  const update = (patch: Partial<View>) => setView((v) => ({ ...v, ...patch }))
  function changeLanguage(language: Lang) {
    setLang(language)
    localStorage.axonLang = language
    setPanel(null)
  }
  useEffect(() => {
    document.documentElement.lang = lang
  }, [lang])
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        if (panel) setPanel(null)
        else setFull(false)
      }
    }
    function outside(e: PointerEvent) {
      if ((panel === 'view' || panel === 'langs') && !(e.target as Element).closest('.popup-wrap'))
        setPanel(null)
    }
    window.addEventListener('keydown', key)
    window.addEventListener('pointerdown', outside)
    return () => {
      window.removeEventListener('keydown', key)
      window.removeEventListener('pointerdown', outside)
    }
  }, [panel])
  useEffect(() => {
    try {
      scene.current = createScene(viewport.current!, data, m.width, inspect, setZoom)
    } catch (err) {
      console.error(err)
      setGlError(true)
    }
    return () => scene.current?.destroy()
  }, [data, m])

  const selected = useMemo(() => r?.patch.edits.map((e) => e.layer * m.width + e.channel) ?? [], [m, r])
  useEffect(() => {
    scene.current?.update(view, selected)
  }, [view, selected])
  useEffect(() => {
    if (panel !== 'weights') return
    const c = new AbortController()
    setWeights([])
    setFailed(false)
    fetch('/api/channel/' + layer + '/' + channel, { signal: c.signal })
      .then(checkResponse)
      .then((x) => x.json())
      .then((x) => {
        if (!c.signal.aborted) setWeights(x.values)
      })
      .catch(() => {
        if (!c.signal.aborted) setFailed(true)
      })
    return () => c.abort()
  }, [layer, channel, panel])
  const close = t('Закрыть', 'Close')
  const restore = t('Сбросить', 'Reset')
  const resetCam = t('Вернуть камеру', 'Reset camera')
  const display = t('Вид карты', 'Map settings')
  const stages: Record<Step, string> = {
    reference: t('Оценка длины', 'Measuring length'),
    load: t('Загрузка модели', 'Loading model'),
    contrast: t('Сравнение активаций', 'Comparing activations'),
    ablation: t('Проверка нейронов', 'Testing channels'),
    calibration: t('Проверка правок', 'Evaluating edits'),
    continuation: t('Проверка начала слова', 'Testing word segments'),
    generate: t('Сравнение ответов', 'Comparing replies'),
    checks: t('Контрольные вопросы', 'Checking accuracy'),
  }
  async function search() {
    setError('')
    setProgress({ step: 'load', n: 0, total: 1 })
    try {
      const result = await discover(target, setProgress, free ? goal.trim() : undefined)
      setReports({ ...reports, [target]: result })
      if (target === 'custom') setPrefix(result.opening ?? '')
      setCustom(undefined)
      setIndex(0)
      scene.current?.home()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setProgress(undefined)
    }
  }
  async function compare() {
    if (!r || busy || !prompt.trim()) return
    setError('')
    setComparing(true)
    try {
      const reply = await post('/api/compare', { target, prompt, patch: r.patch })
      setCustom(await reply.json())
      requestAnimationFrame(() => dock.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setComparing(false)
    }
  }
  const errors: Record<string, string> = {
    '400': t('Уберите служебные маркеры из запроса.', 'Remove special delimiters from your question.'),
    '409': t('Модель уже выполняет запрос. Попробуйте позже.', 'Model busy. Try again shortly.'),
    '412': t('Патч обновлён. Перезагрузите страницу.', 'Patch updated. Reload this page.'),
    '422': t('Сократите запрос до 384 токенов.', 'Shorten the prompt to 384 tokens.'),
    'no-effect': t(
      style
        ? 'Подходящих правок не найдено. Попробуйте уточнить цель.'
        : free
          ? 'Не нашли правку в заданных пределах. Уточните, как должен начинаться ответ.'
          : 'Не нашли подходящую правку.',
      style
        ? 'No eligible change. Try a more specific instruction.'
        : free
          ? 'No eligible edit. Try describing how the reply should start.'
          : 'No eligible edit.',
    ),
  }
  function hits(item: Pair, side: 'before' | 'after') {
    if (target === 'custom' && prefix) return Number(item[side].startsWith(prefix))
    return side === 'before' ? item.beforeCount : item.afterCount
  }
  const before = r?.examples.filter((x) => hits(x, 'before')).length ?? 0
  const after = r?.examples.filter((x) => hits(x, 'after')).length ?? 0
  const total = r?.examples.length ?? 0
  const mean = (key: 'beforeCount' | 'afterCount') =>
    Math.round((r?.examples.reduce((sum, e) => sum + e[key], 0) ?? 0) / Math.max(total, 1))
  const win = (e: Pair) =>
    e.beforeAffinity == null || e.afterAffinity == null
      ? 0
      : Math.sign(e.afterAffinity - e.beforeAffinity)
  const shorter = r?.mode === 'length'
  const row = custom ?? r?.examples[index]
  const count = selected.length
  const subject = target === 'emoji' ? t('эмодзи', 'emoji') : t('знаками «!»', 'exclamation marks')
  const sampleLabel = custom ? t('Ваш запрос', 'Your prompt') : t('Пример', 'Example')
  return (
    <div className={'app' + (full ? ' fullscreen' : '')}>
      <header>
        <Logo />
        <div className="vbar" />
        <button className="model" onClick={() => setPanel('model')}>
          <Box size={18} />
          <span className="model-name">{m.name}</span>
          <span className="tag">{m.dtype}</span>
          <ChevronDown size={15} />
        </button>
        <div className="tools">
          <div className="popup-wrap">
            <button className="lang" aria-label="Language" onClick={() => toggle('langs')}>
              <Globe2 />
              {lang.toUpperCase()}
              <ChevronDown size={14} />
            </button>
            {panel === 'langs' && (
              <div className="popup langmenu">
                {(['ru', 'en'] as const).map((x) => (
                  <button key={x} onClick={() => changeLanguage(x)}>
                    {x === 'ru' ? 'Русский' : 'English'}
                    {x === lang && <Check size={16} />}
                  </button>
                ))}
              </div>
            )}
          </div>
          <button className="icon help" title={t('Справка', 'Help')} onClick={() => setPanel('help')}>
            <CircleHelp />
          </button>
        </div>
      </header>
      <main>
        <div className="workspace">
          <section className="stage">
            <div className="viewport" ref={viewport} />
            {glError && (
              <strong className="gl-error">
                {t(
                  'Для карты включите WebGL 2 в браузере.',
                  'Enable WebGL 2 in your browser to see the map.',
                )}
              </strong>
            )}
            <div className="topline">
              <div className="heading">
                <h1>{t('Карта изменений', 'Weight changes')}</h1>
                <div>
                  {fmt(m.layers * m.width)} {t('нейронов', 'neurons')}
                  <em /> {m.layers} {t('слоя MLP', 'MLP layers')}
                </div>
              </div>
              <div className="viewtools">
                <button
                  className="space glass"
                  onClick={() => update({ flat: !view.flat, spin: false })}
                  title={t('Сменить проекцию', 'Switch projection')}
                >
                  <Box size={17} />
                  {view.flat ? '2D' : '3D'}
                </button>
                <div className="popup-wrap">
                  <button
                    className={'icon glass ' + (panel === 'view' ? 'on' : '')}
                    title={display}
                    onClick={() => toggle('view')}
                  >
                    <SlidersHorizontal />
                  </button>
                  {panel === 'view' && (
                    <div className="popup settings">
                      <h3>
                        {display}
                        <button title={restore} className="icon" onClick={() => setView(defaults)}>
                          <RotateCcw />
                        </button>
                      </h3>
                      {(['pointSize', 'brightness'] as const).map((k) => (
                        <label key={k}>
                          <span>
                            {k === 'pointSize'
                              ? t('Размер точек', 'Point size')
                              : t('Яркость', 'Brightness')}
                            <b>{Math.round(view[k] * 100)}%</b>
                          </span>
                          <input
                            type="range"
                            min=".4"
                            max="2"
                            step=".05"
                            value={view[k]}
                            onChange={(e) => update({ [k]: Number(e.target.value) })}
                          />
                        </label>
                      ))}
                      {(['grid', 'spin', 'isolate'] as const).map((k) => (
                        <label className="check" key={k}>
                          {k === 'grid'
                            ? t('Сетка', 'Grid')
                            : k === 'spin'
                              ? t('Автовращение', 'Auto-rotate')
                              : t('Только выделенные', 'Selection only')}
                          <input
                            type="checkbox"
                            checked={view[k]}
                            disabled={(view.flat && k !== 'isolate') || (k === 'isolate' && !r)}
                            onChange={() => update({ [k]: !view[k] })}
                          />
                        </label>
                      ))}
                    </div>
                  )}
                </div>
                <button
                  className="icon glass"
                  title={full ? close : t('Развернуть', 'Expand')}
                  onClick={() => setFull(!full)}
                >
                  {full ? <Minimize /> : <Maximize />}
                </button>
              </div>
            </div>
            <div className="legend">
              <button
                className={'legend-row ' + (view.isolate ? 'dim' : '')}
                onClick={() => update({ isolate: !view.isolate })}
                title={t('Показать или скрыть фоновые нейроны', 'Toggle background neurons')}
              >
                <i />
                {t('Все нейроны', 'All neurons')}
                <b>{fmt(m.width * m.layers)}</b>
              </button>
              <div className="legend-row">
                <i />
                {t('В патче', 'In patch')}
                <b>{count}</b>
              </div>
            </div>
            <div className="camera glass">
              <button
                className="icon"
                title={t('Отдалить', 'Zoom out')}
                onClick={() => scene.current?.scale(0.83)}
              >
                <Minus />
              </button>
              <button title={resetCam} onClick={() => scene.current?.home()}>
                {zoom}%
              </button>
              <button
                className="icon"
                title={t('Приблизить', 'Zoom in')}
                onClick={() => scene.current?.scale(1.2)}
              >
                <Plus />
              </button>
              <div className="vbar" />
              <button className="icon" title={resetCam} onClick={() => scene.current?.home()}>
                <Focus />
              </button>
            </div>
          </section>
          {row && (
            <section ref={dock} className="dock">
              <div className="dockhead">
                <h2>
                  <MessageSquareText />
                  {t('Сравнение ответов', 'Compare replies')}
                </h2>
                <div className="pages">
                  {custom ? (
                    <button className="back" onClick={() => setCustom(undefined)}>
                      {t('К примерам', 'Back to examples')}
                    </button>
                  ) : (
                    <>
                      <button
                        className="icon"
                        title={t('Предыдущий пример', 'Previous example')}
                        onClick={() => setIndex((index - 1 + total) % total)}
                      >
                        <ChevronLeft />
                      </button>
                      <span>
                        {sampleLabel} {index + 1} / {total}
                      </span>
                      <button
                        className="icon"
                        title={t('Следующий пример', 'Next example')}
                        onClick={() => setIndex((index + 1) % total)}
                      >
                        <ChevronRight />
                      </button>
                    </>
                  )}
                  <button
                    className="icon"
                    title={t('Открыть ответы', 'Expand replies')}
                    onClick={() => setPanel('answer')}
                  >
                    <ArrowUpRight />
                  </button>
                </div>
              </div>
              <Answers key={row.prompt} row={row} t={t} />
            </section>
          )}
        </div>
        <aside>
          <section className="goal">
            <h2>
              <Settings2 />
              {t('Поведение модели', 'Model behavior')}
            </h2>
            {m.bundled && (
              <div className="modes">
                <button disabled={busy} aria-pressed={!free} onClick={() => choose(preset)}>
                  {t('Готовые цели', 'Presets')}
                </button>
                <button disabled={busy} aria-pressed={free} onClick={() => choose('style')}>
                  {t('Своя цель', 'Custom goal')}
                </button>
              </div>
            )}
            {free ? (
              <>
                {m.bundled && (
                  <div className="scope">
                    <label>
                      <input
                        disabled={busy}
                        type="radio"
                        name="scope"
                        checked={style}
                        onChange={() => choose('style')}
                      />
                      {t('Весь ответ', 'Whole reply')}
                    </label>
                    <label>
                      <input
                        disabled={busy}
                        type="radio"
                        name="scope"
                        checked={!style}
                        onChange={() => choose('custom')}
                      />
                      {t('Начало ответа', 'Opening')}
                    </label>
                  </div>
                )}
                <textarea
                  className="instruction"
                  aria-label={t('Опишите изменение', 'Describe the change')}
                  disabled={busy}
                  value={goal}
                  maxLength={240}
                  onChange={(e) => {
                    setGoal(e.target.value)
                    setError('')
                  }}
                  placeholder={
                    style
                      ? t('Например, отвечай короче', 'Try giving shorter answers')
                      : t(
                          'Например, начинай ответы со слова «Привет»',
                          'Try starting each reply with a greeting',
                        )
                  }
                />
                {style && (
                  <div className="suggestions">
                    <button
                      disabled={busy}
                      onClick={() => setGoal(t('Отвечай короче.', 'Give shorter answers.'))}
                    >
                      {t('Короче', 'Shorter')}
                    </button>
                    <button
                      disabled={busy}
                      onClick={() => setGoal(t('Общайся более неформально.', 'Use a more casual tone.'))}
                    >
                      {t('Неформальнее', 'More casual')}
                    </button>
                  </div>
                )}
              </>
            ) : (
              <label className="choose">
                {target === 'emoji' ? <Smile /> : <strong>!</strong>}
                <select
                  disabled={busy}
                  aria-label={t('Цель', 'Goal')}
                  value={target}
                  onChange={(e) => choose(e.target.value as Target)}
                >
                  <option value="emoji">{t('Меньше эмодзи', 'Fewer emoji')}</option>
                  <option value="exclamation">
                    {t('Реже использовать «!»', 'Fewer exclamation marks')}
                  </option>
                </select>
                <ChevronDown />
              </label>
            )}
            <p>
              {style
                ? t(
                    'Для поиска нужен запуск модели. Проверка пройдёт без подсказки.',
                    'Requires inference. Axon compares full replies and tests the edit without the instruction.',
                  )
                : free
                  ? t(
                      'Опишите желаемое начало ответа. Axon подберёт правку весов и проверит её без подсказки.',
                      'Describe how replies should start. Axon will find a weight edit and test it without the instruction.',
                    )
                  : t(
                      'Axon найдёт влияющие на ответы нейроны и проверит правку весов на одинаковых запросах.',
                      'Axon finds influential neurons and tests a weight edit on identical prompts.',
                    )}
            </p>
            <button
              className="primary search"
              disabled={busy || (free && (!goal.trim() || goal.includes('<|')))}
              onClick={search}
            >
              {progress ? (
                <>
                  <LoaderCircle className="spin" />
                  {stages[progress.step]} {progress.total > 1 && progress.n + ' / ' + progress.total}
                </>
              ) : (
                <>
                  <ScanSearch />
                  {t('Найти нейроны', 'Find neurons')}
                </>
              )}
            </button>
            {progress && (
              <p role="status">
                {t(
                  'Идёт локальная проверка. До её завершения видны предыдущие результаты.',
                  'Running locally. Existing results remain visible until the run finishes.',
                )}
              </p>
            )}
          </section>
          {r && (
            <>
              <section className="outcome">
                <div className="rowtitle">
                  <h3>{t('Результат', 'Results')}</h3>
                  <span className="source">
                    {r.live ? t('Новый прогон', 'Live run') : t('Сохранённый прогон', 'Saved run')}
                  </span>
                </div>
                {draft && (
                  <p className="draft">
                    {t('Показан результат для другой цели', 'Showing the result for a different goal')} ·{' '}
                    {r.goal}
                  </p>
                )}
                <div className="summary">
                  <div>
                    {style
                      ? shorter
                        ? t('Средняя длина в токенах', 'Mean tokens per reply')
                        : t('Модель предпочла · до и после', 'Model preference · original vs. edited')
                      : free
                        ? prefix
                          ? t('Ответы с заданным началом', 'Replies starting with the text below')
                          : t('Совпал первый токен с образцом', 'Same first token as the guided model')
                        : t('Ответы с ', 'Replies with ') + subject}
                  </div>
                  <div className="score">
                    <b>
                      {style
                        ? shorter
                          ? mean('beforeCount')
                          : r.examples.filter((e) => win(e) < 0).length
                        : before}
                      {!(style && shorter) && <small> / {total}</small>}
                    </b>
                    <ArrowRight />
                    <b>
                      {style
                        ? shorter
                          ? mean('afterCount')
                          : r.examples.filter((e) => win(e) > 0).length
                        : after}
                      {!(style && shorter) && <small> / {total}</small>}
                    </b>
                  </div>
                  <div className="meter" aria-label={t('Перейти к примеру', 'Go to example')}>
                    {r.examples.map((item, i) => (
                      <button
                        key={i}
                        aria-pressed={!custom && index === i}
                        title={
                          t('Пример ', 'Example ') +
                          (i + 1) +
                          ' · ' +
                          hits(item, 'before') +
                          ' → ' +
                          hits(item, 'after') +
                          (style ? t(' токенов', ' tokens') : '') +
                          '\n' +
                          item.prompt
                        }
                        className={
                          style
                            ? shorter
                              ? item.afterCount < item.beforeCount
                                ? 'removed'
                                : item.afterCount > item.beforeCount
                                  ? 'still'
                                  : ''
                              : win(item) > 0
                                ? 'removed'
                                : win(item) < 0
                                  ? 'still'
                                  : ''
                            : hits(item, 'after')
                              ? free
                                ? 'removed'
                                : 'still'
                              : hits(item, 'before')
                                ? free
                                  ? 'still'
                                  : 'removed'
                                : ''
                        }
                        onClick={() => {
                          setIndex(i)
                          setCustom(undefined)
                        }}
                      />
                    ))}
                  </div>
                  {style && (
                    <>
                      {!shorter && (
                        <div className="stats-info">
                          {t(
                            'Оценка самой модели. Проверьте тон по тексту.',
                            'Model estimate. Check the tone in the replies.',
                          )}
                        </div>
                      )}
                      <div className="metrics">
                        {!shorter && (
                          <span>
                            {t('Токенов', 'Tokens')} · {mean('beforeCount')} → {mean('afterCount')}
                          </span>
                        )}
                        <span>
                          {t('Достигли лимита', 'At limit')} ·{' '}
                          {r.examples.filter((e) => e.beforeCut).length} →{' '}
                          {r.examples.filter((e) => e.afterCut).length}
                        </span>
                      </div>
                    </>
                  )}
                  {target === 'custom' && (
                    <input
                      className="prefix"
                      placeholder={t('Проверить своё начало фразы…', 'Check an exact opening…')}
                      aria-label={t('Начинается с', 'Starts with')}
                      value={prefix}
                      maxLength={80}
                      onChange={(e) => setPrefix(e.target.value)}
                    />
                  )}
                  <div className="out-caption">
                    {t('Нейронов в патче', 'Edited channels')} <b>{count}</b>
                    <em />
                    {t('Весов', 'Weight entries')} <b>{fmt(count * m.hidden)}</b>
                  </div>
                </div>
                {free && (
                  <p className="accuracy">
                    {t('Контрольные ответы', 'Control accuracy')} · {correct(r, 'before')}/
                    {r.checks.length} → {correct(r, 'after')}/{r.checks.length}
                  </p>
                )}
                <button className="link" onClick={() => setPanel('detail')}>
                  <Info size={15} />
                  {t('Как получен результат', 'How it works')} <ChevronRight size={14} />
                </button>
              </section>
              <section className="ask">
                <h3>{t('Проверить на своём запросе', 'Try your own prompt')}</h3>
                <textarea
                  maxLength={512}
                  value={prompt}
                  disabled={busy}
                  onChange={(e) => {
                    setPrompt(e.target.value)
                    setError('')
                  }}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) compare()
                  }}
                  placeholder={t(
                    'Например, поздравь друга с победой в марафоне…',
                    'Try a short message celebrating a marathon win…',
                  )}
                />
                <button className="outline compare" disabled={busy || !prompt.trim()} onClick={compare}>
                  {comparing ? (
                    <LoaderCircle className="spin" size={16} />
                  ) : (
                    <CornerDownLeft size={16} />
                  )}
                  {comparing ? t('Генерация…', 'Generating…') : t('Сравнить ответы', 'Compare replies')}
                </button>
              </section>
              {error && (
                <p role="alert">
                  {errors[error] ??
                    t(
                      'Не удалось выполнить запрос. Проверьте журнал сервера.',
                      'Request failed. Check the server log.',
                    )}
                </p>
              )}
              <footer>
                <button
                  disabled={busy}
                  className="outline export"
                  onClick={() => saveFile(body, r.target + '.patch.json')}
                >
                  <Download size={17} />
                  {t('Скачать патч', 'Download patch')} · {size}
                </button>
                <small>
                  {t(
                    'JSON с правками. Файл модели не меняется.',
                    'JSON edits only. Original checkpoint stays intact.',
                  )}
                </small>
              </footer>
            </>
          )}
          {!r && error && (
            <p role="alert">{errors[error] || t('Не удалось выполнить поиск', 'Search failed')}</p>
          )}
        </aside>
      </main>
      {panel && panel !== 'langs' && panel !== 'view' && (
        <div
          className="backdrop"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setPanel(null)
          }}
        >
          <article className={panel} role="dialog" aria-modal="true">
            <h2>
              {
                {
                  model: m.name,
                  weights: 'MLP ' + layer + ' · #' + channel,
                  detail: t('Проверка правки', 'Evaluating the edit'),
                  help: t('Как работает Axon', 'Using Axon'),
                  answer: t('Сравнение ответов', 'Compare replies'),
                }[panel]
              }
              <button title={close} className="icon" onClick={() => setPanel(null)}>
                <X />
              </button>
            </h2>
            {panel === 'answer' && row && <Answers row={row} t={t} />}
            {panel === 'model' && (
              <>
                <p>{m.name}</p>
                {[
                  [t('Параметры файла', 'Checkpoint parameters'), fmt(m.parameters)],
                  [t('Файл весов', 'Weights file'), (m.bytes / 1e9).toFixed(2) + ' GB'],
                  [t('Формат', 'Format'), 'Safetensors · ' + m.dtype],
                  [t('Каналы MLP', 'MLP channels'), m.layers + ' × ' + fmt(m.width)],
                  [t('Ревизия', 'Revision'), m.revision.slice(0, 12)],
                ].map(([k, v]) => (
                  <div className="model-line" key={k}>
                    {k}
                    <b>{v}</b>
                  </div>
                ))}
                <p>
                  {t(
                    'Для поиска и проверки нужен инференс с доступом к весам MLP. Axon читает плотные веса BF16, F16 и F32 совместимых моделей. Квантованные файлы пока не поддерживаются.',
                    'Search and comparison require inference and access to MLP weights. Dense BF16, F16 and F32 weights are supported. Quantized files are unsupported.',
                  )}
                </p>
              </>
            )}
            {panel === 'help' && (
              <>
                <p>
                  {t(
                    'Выберите готовую цель или опишите свою. «Найти нейроны» запускает локальный поиск без обучения. Выберите «Весь ответ» для тона и длины или «Начало ответа» для конкретной фразы. Поиск требует инференса и доступа к весам. Всегда читайте ответы целиком.',
                    'Choose a preset or describe your goal. Find neurons runs locally without training. Use Whole reply for tone or length, and Opening for an exact prefix. Search requires local inference with access to weights. Always read the full replies.',
                  )}
                </p>
                <p>
                  {t(
                    'Зелёные точки — каналы, веса которых затронул патч. Остальные дают контекст. Положение стилизовано на основе весов и не доказывает общую функцию. Нажмите на любую точку для проверки.',
                    'Green points are channels affected by the patch. Other points give context. The stylized layout uses actual weights. Proximity does not establish a shared function. Click a point to inspect it.',
                  )}
                </p>
                <p>
                  {t(
                    'Задайте свой вопрос и сравните ответы. Патч переносится на отдельную копию весов командой materialize.py. Инструкция есть в README.',
                    'Enter a prompt to compare replies. Use materialize.py to apply a downloaded patch to a separate checkpoint. See the README for instructions.',
                  )}
                </p>
              </>
            )}
            {panel === 'detail' && r && <Details width={m.width} r={r} t={t} inspect={inspect} />}
            {panel === 'weights' && (
              <>
                <p>
                  {selected.includes(focus)
                    ? r?.patch.edits[selected.indexOf(focus)].delta
                      ? t(
                          'Патч прибавляет вектор к исходным весам этого канала.',
                          'The patch adds a vector to the original weights of this channel.',
                        )
                      : t(
                          'Этот канал входит в патч. Множитель весов ',
                          'Included in the patch. Weight multiplier ',
                        ) + r?.patch.edits[selected.indexOf(focus)].scale
                    : t('Этот канал остался без изменений.', 'This channel is unchanged.')}
                </p>
                <p>
                  {t('Исходные веса', 'Original weights')} · down_proj · {fmt(m.hidden)}
                </p>
                {failed ? (
                  <p role="alert">{t('Ошибка чтения', 'Read failed')}</p>
                ) : (
                  <WeightChart values={weights} t={t} />
                )}
                <button
                  disabled={!weights.length}
                  className="outline"
                  onClick={() =>
                    saveFile(
                      'dimension,weight\n' + weights.map((v, i) => i + ',' + v).join('\n'),
                      'axon-' + layer + '-' + channel + '.csv',
                      'text/csv',
                    )
                  }
                >
                  <Download size={16} />
                  {t('Скачать CSV', 'Download CSV')}
                </button>
              </>
            )}
          </article>
        </div>
      )}
    </div>
  )
}
function checkResponse(r: Response) {
  if (!r.ok) throw Error(String(r.status))
  return r
}
const root = createRoot(document.getElementById('root')!)
root.render(
  <div className="start">
    <Logo />
    <LoaderCircle className="spin" />
  </div>,
)
Promise.all([
  fetch('/api/reports')
    .then(checkResponse)
    .then((r) => r.json()),
  fetch('/api/model')
    .then(checkResponse)
    .then((r) => r.json()),
  fetch('/api/atlas')
    .then(checkResponse)
    .then((r) => r.arrayBuffer()),
])
  .then(([saved, model, buffer]) =>
    root.render(<App model={model} saved={saved} data={new Float32Array(buffer)} />),
  )
  .catch(() =>
    root.render(
      <div className="start">
        <Logo /> {localStorage.axonLang === 'en' ? 'Server unavailable' : 'Сервер недоступен'}
        <button onClick={() => location.reload()}>
          <RotateCcw />
        </button>
      </div>,
    ),
  )
