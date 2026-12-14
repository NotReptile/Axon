import { useEffect, useRef, useState } from 'react'
import {
  TriangleAlert,
  ChevronLeft,
  ChevronRight,
  Download,
  FileJson,
  Layers,
  LoaderCircle,
  X,
} from 'lucide-react'
import { Answers, Impact, type DisplayPair, type Tr } from './answers'
import {
  post,
  readReport,
  saveFile,
  type Changes,
  type Patch,
  type Progress,
  type Report,
} from './discovery'
import './mixer.css'

type Option = { id: string; target: string; goal: string | null; count: number }
type Conflict = { layer: number; channel: number; groups: string[][] }
type Metric = { before: number; after: number }
type Joint = {
  examples: DisplayPair[]
  checks: (DisplayPair & { expected: string })[]
  metrics: { emoji: Metric; exclamation: Metric }
  textChanges: Changes
}
type Props = { t: Tr; current: Report | null; disabled: boolean; onBusy: (busy: boolean) => void }

function save(data: unknown, name: string) {
  saveFile(JSON.stringify(data, null, 2) + '\n', 'combined.' + name + '.json')
}

export function PatchMixer({ t, current, disabled, onBusy }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [options, setOptions] = useState<Option[]>([])
  const [ids, setIds] = useState<string[]>([])
  const [patch, setPatch] = useState<Patch>()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [conflicts, setConflicts] = useState<Conflict[]>([])
  const [prompt, setPrompt] = useState('')
  const [reply, setReply] = useState<DisplayPair>()
  const [result, setResult] = useState<Joint>()
  const [progress, setProgress] = useState<Progress>()
  const [index, setIndex] = useState(0)
  const [running, setRunning] = useState(false)
  const title = t('Объединить патчи', 'Combine patches')
  const labels: Record<string, string> = {
    emoji: t('Меньше эмодзи', 'Fewer emoji'),
    exclamation: t('Меньше знаков «!»', 'Fewer exclamation marks'),
  }

  const names = new Map(options.map((o) => [o.id, o.goal ?? labels[o.target]]))
  const conflicting = new Set(conflicts.flatMap((c) => c.groups.flat()))

  function select(next: string[]) {
    setPatch(undefined)
    setConflicts([])
    setError('')
    setResult(undefined)
    setReply(undefined)
    setIndex(0)
    setIds(next)
  }

  function keep(conflict: Conflict, group: string[]) {
    const remove = new Set(conflict.groups.filter((g) => g !== group).flat())
    select(ids.filter((id) => !remove.has(id)))
  }

  async function open() {
    dialog.current?.showModal()
    if (running || loading) return
    setLoading(true)
    setError('')
    try {
      const res = await fetch('/api/patches')
      if (!res.ok) throw Error()
      const list: Option[] = await res.json()
      const id = [...list]
        .reverse()
        .find((o) => o.target === current?.target && (o.goal ?? undefined) === current?.goal)?.id
      const valid = ids.filter((k) => list.some((o) => o.id === k))
      if (valid.length !== ids.length || !options.length) select(valid.length ? valid : id ? [id] : [])
      setOptions(list)
    } catch {
      setError('catalog')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (ids.length < 2) return
    const controller = new AbortController()
    async function prepare() {
      try {
        const res = await fetch('/api/combine', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ ids }),
          signal: controller.signal,
        })
        const data = await res.json()
        if (controller.signal.aborted) return
        if (res.status === 422 && data.conflicts?.length) setConflicts(data.conflicts)
        else if (!res.ok) setError(String(res.status))
        else setPatch(data)
      } catch {
        if (!controller.signal.aborted) setError('failed')
      }
    }
    void prepare()
    return () => controller.abort()
  }, [ids])

  async function run(batch: boolean) {
    if (!patch || running) return
    setError('')
    setRunning(true)
    onBusy(true)
    try {
      if (batch) {
        setProgress({ step: 'load', n: 0, total: 1 })
        const report = await readReport<Joint>(
          await post('/api/combine', { ids, evaluate: true }),
          setProgress,
        )
        setResult(report)
        setIndex(0)
        setReply(undefined)
      } else {
        const res = await post('/api/combine', { ids, prompt })
        setReply(await res.json())
      }
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setRunning(false)
      setProgress(undefined)
      onBusy(false)
    }
  }

  const row = reply ?? result?.examples[index]
  const errors: Record<string, string> = {
    '409': t('Модель занята. Попробуйте позже.', 'Model busy. Try again shortly.'),
    '412': t('Список изменился. Откройте окно заново.', 'Reopen this window to refresh the patch list.'),
    '422': t('Сократите запрос.', 'Shorten the prompt.'),
    '400': t('Проверьте текст запроса.', 'Check the prompt for special delimiters.'),
    catalog: t('Не удалось загрузить патчи.', 'Could not load patches.'),
  }
  return (
    <>
      <button className="mix-launch" aria-label={title} title={title} disabled={disabled} onClick={open}>
        <Layers size={17} />
        <span>{title}</span>
      </button>
      <dialog ref={dialog} className="mixer" aria-label={title}>
        <div className="mix-heading">
          <h2>
            <Layers size={19} />
            {title}
          </h2>
          <button
            className="icon"
            aria-label={t('Закрыть', 'Close')}
            onClick={() => dialog.current?.close()}
          >
            <X size={19} />
          </button>
        </div>
        <div className="mix-grid">
          <section>
            <h3>
              {t('Выбрано', 'Selected')} · {ids.length}
            </h3>
            <p>
              {t(
                'Выберите два или больше патчей для одной модели. Здесь также появятся результаты новых поисков.',
                'Select two or more patches for this model. New searches also appear here.',
              )}
            </p>
            <div className="mix-options">
              {options.map((o) => (
                <label
                  key={o.id}
                  className={conflicting.has(o.id) ? 'mix-conflicting' : undefined}
                  title={o.id}
                >
                  <input
                    type="checkbox"
                    checked={ids.includes(o.id)}
                    aria-invalid={conflicting.has(o.id) || undefined}
                    aria-describedby={conflicting.has(o.id) ? 'conflict-hint' : undefined}
                    disabled={running || loading}
                    onChange={(e) =>
                      select(e.target.checked ? [...ids, o.id] : ids.filter((k) => k !== o.id))
                    }
                  />
                  <span>{names.get(o.id)}</span>
                  {conflicting.has(o.id) && (
                    <TriangleAlert className="conflict-flag" size={16} aria-hidden="true" />
                  )}
                  <small aria-hidden="true">{o.count}</small>
                </label>
              ))}
            </div>
            {!loading && options.length < 2 && (
              <p>{t('Запустите поиск ещё одной цели.', 'Run a search for another goal first.')}</p>
            )}
            <button
              className="primary mix-save"
              disabled={!patch || loading}
              onClick={() => save(patch, 'patch')}
            >
              <Download size={16} />
              {t('Скачать общий патч', 'Download combined patch')}
            </button>
            <p className="mix-note">
              {patch && (
                <b>
                  {t('Каналов', 'Channels')} · {patch.edits.length} ·{' '}
                </b>
              )}
              {t('Один JSON. Исходные веса сохранены.', 'One JSON file. Source weights stay intact.')}
            </p>
          </section>
          <section>
            {conflicts.length > 0 ? (
              <div className="mix-conflicts">
                <h3>
                  <TriangleAlert size={18} aria-hidden="true" />
                  {t('Конфликт патчей', 'Patch conflict')}
                </h3>
                <p id="conflict-hint">
                  {t(
                    'Выберите одну из правок для каждого спорного канала. Совместимые патчи останутся включёнными.',
                    'Choose one edit for each conflicting channel. Compatible patches stay selected.',
                  )}
                </p>
                {conflicts.map((c) => (
                  <div className="mix-conflict" key={c.layer + '-' + c.channel}>
                    <div role="alert" className="conflict-channel">
                      {t('Канал', 'Channel')}{' '}
                      <b>
                        MLP {c.layer} #{c.channel}
                      </b>
                    </div>
                    {c.groups.map((group) => {
                      const name = group.map((id) => names.get(id)).join(' + ')
                      return (
                        <div key={group[0]} className="conflict-choice">
                          <span>{name}</span>
                          <button
                            aria-label={t('Оставить ', 'Keep ') + name}
                            onClick={() => keep(c, group)}
                          >
                            {t('Оставить', 'Keep')}
                          </button>
                        </div>
                      )
                    })}
                  </div>
                ))}
              </div>
            ) : (
              <>
                <h3>{t('Совместный эффект', 'Combined effect')}</h3>
                <p>
                  {t(
                    'Патчи могут влиять друг на друга. Сравните с исходной моделью на одинаковых запросах.',
                    'Edits can interact. Compare the combination with the original on identical prompts.',
                  )}
                </p>
                <textarea
                  maxLength={512}
                  value={prompt}
                  disabled={running}
                  aria-label={t('Запрос для общего патча', 'Combined patch prompt')}
                  placeholder={t(
                    'Например, придумай подпись к фото котёнка…',
                    'Try a caption for a sleeping kitten…',
                  )}
                  onChange={(e) => setPrompt(e.target.value)}
                />
                <div className="mix-actions">
                  <button
                    className="outline"
                    disabled={!patch || loading || running || !prompt.trim()}
                    onClick={() => run(false)}
                  >
                    {t('Сравнить ответы', 'Compare replies')}
                  </button>
                  <button
                    className="outline"
                    disabled={!patch || loading || running}
                    onClick={() => run(true)}
                  >
                    {t('Проверить на 20 запросах', 'Run 20 prompts')}
                  </button>
                </div>
                {running && (
                  <p role="status">
                    <LoaderCircle size={16} className="spin" />{' '}
                    {progress && progress.step !== 'load'
                      ? (progress.step === 'checks'
                          ? t('Контроль', 'Checks')
                          : t('Примеры', 'Examples')) +
                        ' · ' +
                        (progress.n + 1) +
                        ' / ' +
                        progress.total
                      : t('Генерация…', 'Generating…')}
                  </p>
                )}
                {error && (
                  <p role="alert">
                    {errors[error] ?? t('Не удалось выполнить запрос.', 'The request failed.')}
                  </p>
                )}
                {result && <JointResults result={result} t={t} />}
                {result && (
                  <div className="mix-pages">
                    {reply ? (
                      <button onClick={() => setReply(undefined)}>
                        {t('К примерам', 'Back to examples')}
                      </button>
                    ) : (
                      <>
                        <button
                          aria-label={t('Назад', 'Previous')}
                          onClick={() =>
                            setIndex((index + result.examples.length - 1) % result.examples.length)
                          }
                        >
                          <ChevronLeft size={17} />
                        </button>
                        {index + 1} / {result.examples.length}
                        <button
                          aria-label={t('Далее', 'Next')}
                          onClick={() => setIndex((index + 1) % result.examples.length)}
                        >
                          <ChevronRight size={17} />
                        </button>
                      </>
                    )}
                    <button onClick={() => save(result, 'report')}>
                      <FileJson size={15} />
                      {t('Скачать отчёт', 'Download report')}
                    </button>
                  </div>
                )}
                {row && <Answers row={row} t={t} />}
              </>
            )}
          </section>
        </div>
      </dialog>
    </>
  )
}

function JointResults({ result: r, t }: { result: Joint; t: Tr }) {
  const correct = (side: 'before' | 'after') =>
    r.checks.filter((row) => row[side].trim() === row.expected).length
  const atLimit = (side: 'beforeCut' | 'afterCut') => r.examples.filter((row) => row[side]).length
  return (
    <div className="joint-results">
      {Object.entries(r.metrics).map(([k, v]) => (
        <div key={k}>
          {k === 'emoji' ? t('С эмодзи', 'With emoji') : t('Со знаком «!»', 'With exclamation marks')}{' '}
          <b>
            {v.before} → {v.after} / {r.examples.length}
          </b>
        </div>
      ))}
      <div>
        {t('Контрольные ответы', 'Control accuracy')}{' '}
        <b>
          {correct('before')} → {correct('after')} / {r.checks.length}
        </b>
      </div>
      <div>
        {t('Достигли лимита', 'At limit')}{' '}
        <b>
          {atLimit('beforeCut')} → {atLimit('afterCut')}
        </b>
      </div>
      <Impact t={t} changes={r.textChanges} symbols={t('эмодзи, «!»', 'emoji, “!”')} />
    </div>
  )
}
