import type { Pair, Changes } from './discovery'

export type Tr = (ru: string, en: string) => string
export type DisplayPair = Pick<Pair, 'prompt' | 'before' | 'after' | 'beforeCut' | 'afterCut'> &
  Partial<Pair>

export function Impact({ changes, symbols, t }: { changes: Changes; symbols: string; t: Tr }) {
  return (
    <div
      className="impact"
      title={t(
        'Сравнение текста. Изменение не обязательно означает ошибку.',
        'Text comparison. A change does not necessarily mean an error.',
      )}
    >
      <span>
        <b>{changes.identical}</b> {t('дословно', 'identical')}
      </span>
      <span>
        <b>{changes.symbolsOnly}</b> {t('только ', 'only ')}
        {symbols}
        {t(' и пробелы', ' or spaces')}
      </span>
      <span>
        <b>{changes.other}</b> {t('изменился текст', 'other text changed')}
      </span>
    </div>
  )
}

export function Answers({ row, t }: { row: DisplayPair; t: Tr }) {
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
