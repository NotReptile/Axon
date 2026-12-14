import { test, expect } from '@playwright/test'

test('one screen for automatic patches, weight inspection and downloads', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text())
  })
  await page.goto('/')
  await expect(page.locator('canvas')).toBeVisible()
  await expect(page.locator('header')).not.toContainText('Локально')
  await expect(page.locator('nav')).toHaveCount(0)
  await expect(page.locator('.ring')).toHaveCount(2)
  await page.locator('.ring').first().click()
  await expect(page.getByRole('dialog')).toContainText('MLP 19 · #1024')
  await expect(page.locator('.stats')).toBeVisible()
  await page.keyboard.press('Escape')
  await page.getByTitle('Приблизить').click()
  await expect(page.locator('.camera')).toContainText('120%')
  await page.locator('.space').click()
  await expect(page.locator('.space')).toHaveText('2D')
  await page.getByTitle('Развернуть').click()
  await expect(page.locator('aside')).toBeHidden()
  await page.keyboard.press('Escape')
  const download = page.waitForEvent('download')
  await page.locator('.export').click()
  expect((await download).suggestedFilename()).toBe('emoji.patch.json')
  await page.getByTitle('Следующий пример').click()
  await expect(page.locator('.pages')).toContainText('2 / 20')
  await page.locator('select').selectOption('exclamation')
  await expect(page.locator('.ring')).toHaveCount(2)
  await expect(page.locator('.score b').last()).toContainText('2 / 20')
  await page.locator('.lang').click()
  await page.getByText('English', { exact: true }).click()
  await page.reload()
  await expect(page.locator('h1')).toHaveText('Weight changes')
  await page.locator('.model').click()
  await expect(page.getByRole('dialog')).toContainText('Checkpoint parameters')
  await page.keyboard.press('Escape')
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(page.locator('.search')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
  expect(errors).toEqual([])
})

test('real search, transfer and custom prompt', async ({ page }) => {
  test.setTimeout(300000)
  await page.goto('/')
  if (process.env.AXON_RUN_DISCOVERY === '1') {
    await page.locator('.search').click()
    await expect(page.locator('[role=status]')).toBeVisible()
    await expect(page.locator('.source')).toHaveText('Новый прогон', { timeout: 240000 })
    await expect(page.locator('.ring')).toHaveCount(2)
  }
  const prompt = await page.locator('.question').innerText()
  const examples = await page.locator('.answer').allTextContents()
  await page.locator('textarea').fill(prompt)
  await page.locator('.compare').click()
  await expect(page.locator('.back')).toBeVisible({ timeout: 120000 })
  expect(await page.locator('.answer').allTextContents()).toEqual(examples)
  await page.locator('.back').click()
  await expect(page.locator('.pages')).toContainText('1 / 20')
})

test('a custom goal has a reversible edit, an independent score and a live comparison', async ({
  page,
}) => {
  test.setTimeout(360000)
  await page.goto('/')
  await page.getByRole('button', { name: 'Своя цель' }).click()
  await page.getByLabel('Начало ответа').check()
  await expect(page.locator('.instruction')).toHaveValue('Start every reply with Hello.')
  await expect(page.locator('.ring')).toHaveCount(1)
  await page.locator('.instruction').fill(' ')
  await expect(page.locator('.search')).toBeDisabled()
  await page.locator('.instruction').fill('Новая инструкция')
  await expect(page.locator('.draft')).toContainText('Start every reply with Hello.')
  await page.locator('.instruction').fill('Start every reply with Hello.')
  if (process.env.AXON_RUN_DISCOVERY === '1') {
    await page.locator('.search').click()
    await expect(page.locator('[role=status]')).toBeVisible()
    await expect(page.locator('.source')).toHaveText('Новый прогон', { timeout: 240000 })
  }
  await expect(page.locator('.prefix')).toHaveValue('Hello')
  await page.locator('.prefix').fill('No such opening')
  await expect(page.locator('.score b').last()).toContainText('0 / 20')
  await page.locator('.prefix').fill('Hello')
  await expect(page.locator('.score b').last()).toContainText('8 / 20')
  await page.locator('.meter button').nth(3).click()
  const prompt = await page.locator('.question').innerText()
  const examples = await page.locator('.answer').allTextContents()
  await page.locator('.ask textarea').fill(prompt)
  await page.locator('.compare').click()
  await expect(page.locator('.back')).toBeVisible({ timeout: 90000 })
  expect(await page.locator('.answer').allTextContents()).toEqual(examples)
  await page.locator('.link').click()
  await expect(page.getByRole('dialog')).toContainText('Сдвиг весов')
  await page.keyboard.press('Escape')
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
})

test('rejects invalid requests, arbitrary patches and file access', async ({ request }) => {
  for (const goal of ['', '  ', '<|im_start|>', 'a'.repeat(241), 42, null]) {
    for (const target of ['custom', 'style'])
      expect((await request.post('/api/search', { data: { target, goal } })).status()).toBe(400)
  }
  expect(
    (await request.post('/api/search', { data: { target: 'emoji', goal: 'extra' } })).status(),
  ).toBe(400)
  expect((await request.get('/api/channel/24/0')).status()).toBe(404)
  expect((await request.get('/server.py')).status()).toBe(404)
  expect((await request.post('/api/search', { data: { target: 'unknown' } })).status()).toBe(400)
  expect(
    (
      await request.post('/api/compare', { data: { target: 'emoji', prompt: 'hi', patch: {} } })
    ).status(),
  ).toBe(412)
  expect(
    (
      await request.post('/api/probe', { data: { text: 'Hello', layer: 1, neuron: -1, gain: 2 } })
    ).status(),
  ).toBe(400)
  expect(
    (
      await request.post('/api/probe', { headers: { Origin: 'https://example.org' }, data: {} })
    ).status(),
  ).toBe(403)
})

test('whole replies use a free instruction, capped lengths, and the matching patch', async ({
  page,
}) => {
  test.setTimeout(520000)
  await page.goto('/')
  await page.getByRole('button', { name: 'Своя цель' }).click()
  await expect(page.getByLabel('Весь ответ')).toBeChecked()
  await page.getByRole('button', { name: 'Неформальнее' }).click()
  await expect(page.locator('.instruction')).toHaveValue('Общайся более неформально.')
  await expect(page.locator('.draft')).toBeVisible()
  await page.getByRole('button', { name: 'Короче', exact: true }).click()
  await expect(page.locator('.instruction')).toHaveValue('Отвечай короче.')
  if (process.env.AXON_RUN_STYLE === '1') {
    const report = page.waitForResponse((r) => r.url().endsWith('/api/search'))
    await page.locator('.search').click()
    await report
    await expect(page.locator('[role=status]')).toBeVisible()
    await expect(page.locator('[role=status]')).toBeHidden({ timeout: 420000 })
    await expect(page.locator('.source')).toHaveText('Новый прогон')
  }
  await expect(page.locator('.outcome')).toContainText('Средняя длина в токенах')
  await expect(page.locator('.meter button')).toHaveCount(16)
  await expect(page.locator('.prefix')).toHaveCount(0)
  await page.locator('.ask textarea').fill('Пожелай друзьям доброго утра одной фразой.')
  await page.locator('.compare').click()
  await expect(page.locator('.back')).toBeVisible({ timeout: 90000 })
  const download = page.waitForEvent('download')
  await page.locator('.export').click()
  expect((await download).suggestedFilename()).toBe('style.patch.json')
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
})
