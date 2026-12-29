// Both pictures are independent references. Navigation never fetches a photograph.
(() => {
  const dock = document.getElementById('together')
  const theme = document.getElementById('pair-theme')
  const main = document.getElementById('pair-open')
  const layout = document.getElementById('pair-layout')
  const advice = document.getElementById('pair-tip')
  const sheets = Array.from(dock.querySelectorAll('.twin'))
  const selectors = sheets.map(s => s.querySelector('select'))
  const entries = new Map(Array.from(document.querySelectorAll('.entry'), r => [r.dataset.id, r]))
  for (const selector of selectors) {
    for (const group of luoyangGuide.times) {
      const block = document.createElement('optgroup')
      block.label = group
      for (const [id, article] of entries) {
        const r = article.dataset
        if (r.time !== group) continue
        const outfit = r.wear === '无' ? '' : ' · ' + r.wear
        block.append(new Option(id+' · '+r.site+' · '+r.role+outfit, id))
      }
      selector.append(block)
    }
  }
  const custom = theme.options.length - 1
  let session = 0
  const populate = (column, article) => {
    const data = article.dataset
    const text = [data.time,data.site,data.role,data.wear==='无'?'':data.wear]
    column.querySelector('.twin-title').textContent = text.filter(Boolean).join(' · ')
    column.querySelector('.twin-check').textContent = article.querySelector('.entry-body p:last-child').textContent.replace(/^复核/,'')
    const note = column.querySelector('.twin-activity')
    note.hidden = !data.event
    note.textContent = data.event ? '活动 · ' + data.event : ''
    const links = Array.from(article.querySelectorAll('.source-links a'), a => a.cloneNode(true))
    links[0].textContent = '实拍'
    links[1].textContent = '出处'
    const detail = document.createElement('a')
    detail.href = '#' + article.id
    detail.textContent = '分区'
    column.querySelector('.twin-source').replaceChildren(...links,detail)
  }
  const show = active => {
    const turn = ++session
    const same = selectors[0].value === selectors[1].value
    main.textContent = active ? '收起两张实拍' : '联网加载两张实拍'
    main.setAttribute('aria-expanded', String(active))
    main.disabled = same
    advice.textContent = same ? '请为两侧选不同的照片。' :
      theme.selectedOptions[0]?.dataset.advice || '分别看两幅里最亮的物体、人物受光的一侧和最暗的背景。先找出各自想留住的层次。'
    sheets.forEach((column, index) => {
      const current = entries.get(selectors[index].value)
      populate(column,current)
      const slot = column.querySelector('.twin-picture')
      slot.replaceChildren()
      slot.classList.toggle('open',active)
      if (!active) {
        // These are measured patches of color, not a scaled-down photograph.
        const strip = document.createElement('div')
        strip.className = 'twin-palette'
        strip.setAttribute('aria-label','局部取样颜色')
        for (const dot of current.querySelectorAll('.sample-dot')) {
          const sample = document.createElement('span')
          sample.style.backgroundColor = dot.style.getPropertyValue('--color')
          sample.title = dot.parentElement.textContent
          strip.append(sample)
        }
        slot.append(strip)
        return
      }
      const [w,h] = current.querySelector('.inspect').dataset.imageSize.split(',').map(Number)
      slot.textContent = '正在读取…'
      const link = column.querySelector('.twin-source a').cloneNode(false)
      const picture = new Image()
      picture.alt = current.dataset.observation
      picture.referrerPolicy = 'no-referrer'
      picture.onerror = () => {
        if (turn === session) slot.textContent = '未能加载，可点出处看原文。'
      }
      picture.onload = () => {
        if (turn !== session) return
        if (picture.naturalWidth !== w || picture.naturalHeight !== h) {
          slot.textContent = '来源尺寸有变，请核对出处。'
          return
        }
        link.append(picture)
        slot.replaceChildren(link)
      }
      picture.src = link.href
    })
  }
  const choose = opt => {
    theme.selectedIndex = opt.index
    if (opt.value) {
      const ids = opt.value.split('/')
      selectors.forEach((el,index) => el.value = ids[index])
    }
    show(false)
  }
  theme.addEventListener('change', () => choose(theme.selectedOptions[0]))
  selectors.forEach(el => el.addEventListener('change', () => choose(theme.options[custom])))
  layout.addEventListener('click', () => {
    const full = dock.classList.toggle('stacked')
    layout.setAttribute('aria-pressed', String(full))
    layout.textContent = full ? '并排看' : '上下看'
  })
  main.addEventListener('click', () => show(main.getAttribute('aria-expanded') !== 'true'))
  const groups = theme.querySelectorAll('optgroup')
  for (const el of document.querySelectorAll('[data-spread],[data-atlas]')) {
    const {spread,atlas} = el.dataset
    const group = groups[spread ? 2 : 1]
    el.addEventListener('click', () => choose(group.children[spread ? Number(spread)-1 : Number(atlas)]))
    el.hidden = false
  }
  choose(theme.options[0])
  document.querySelectorAll('#pair-nav,.dual-link,#together').forEach(x => x.hidden=false)
})()
