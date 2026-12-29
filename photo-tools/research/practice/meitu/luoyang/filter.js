(() => {
  const find = id => document.getElementById(id)
  const form = find('filters')
  const entries = Array.from(document.querySelectorAll('.entry'), el => ({
    ...el.dataset, measured: !!el.querySelector('details'), el
  }))
  const pageSize = 10
  const pagers = Array.from(document.querySelectorAll('.page-switch'))
  let results = entries, current = 0, expanded = false
  function pageOfResults(n = 0) {
    const pages = Math.ceil(results.length/pageSize)
    current = Math.max(0, Math.min(n, pages-1))
    const start = expanded ? 0 : current*pageSize
    const end = expanded ? results.length : Math.min(start+pageSize, results.length)
    const visible = new Set(results.slice(start,end))
    for (const row of entries) {
      const hidden = !visible.has(row)
      if (row.el.hidden !== hidden) row.el.hidden = hidden
    }
    const total = find('total')
    total.dataset.count = String(results.length)
    total.textContent = '找到 ' + results.length + ' 个图件，其中 ' +
      results.filter(x => luoyangGuide.portraits.includes(x.role)).length + ' 个以人像为主，' +
      results.filter(x => x.event).length + ' 个有活动标注。' +
      (pages>1 && !expanded ? '当前显示第 ' + (start+1) + ' 至 ' + end + ' 个。' : '')
    find('empty').hidden = results.length > 0
    for (const nav of pagers) {
      nav.hidden = pages<=1
      const choose = nav.querySelector('select')
      if (choose.options.length !== pages) {
        choose.replaceChildren()
        for (let i=0; i<pages; ++i) choose.add(new Option((i+1) + ' / ' + pages,String(i)))
      }
      choose.value = String(current)
      choose.disabled = expanded
      nav.querySelector('.prev').disabled = expanded || current===0
      nav.querySelector('.next').disabled = expanded || current===pages-1
      const toggle = nav.querySelector('.expand')
      toggle.textContent = expanded ? '每页十张' : '展开全部'
      toggle.setAttribute('aria-pressed',String(expanded))
    }
  }
  const go = n => {
    pageOfResults(n)
    find('total').scrollIntoView({block:'start'})
  }
  for (const nav of pagers) {
    nav.querySelector('select').addEventListener('change', e => go(Number(e.target.value)))
    nav.querySelector('.prev').addEventListener('click', () => go(current-1))
    nav.querySelector('.next').addEventListener('click', () => go(current+1))
    nav.querySelector('.expand').addEventListener('click', () => {
      expanded = !expanded
      go(current)
    })
  }
  const filter = () => {
    const {q, ...filters} = Object.fromEntries(new FormData(form))
    results = luoyangGuide.query(entries, q, filters)
    expanded = false
    pageOfResults()
  }
  const reset = () => { form.reset(); filter() }
  form.addEventListener('submit', e => {
    e.preventDefault()
    filter()
    find('total').scrollIntoView({block:'start'})
  })
  form.addEventListener('input', filter)
  form.addEventListener('change', e => { if (e.target.tagName === 'SELECT') filter() })
  find('clear').addEventListener('click', () => { reset(); find('q').focus() })
  for (const a of document.querySelectorAll('[data-preset]')) {
    a.addEventListener('click', () => {
      form.reset()
      find('q').value = a.dataset.preset
      filter()
      find('total').scrollIntoView({block:'start'})
    })
  }
  function reveal(hash) {
    if (!hash.startsWith('#case-')) return
    const target = find(hash.slice(1))
    if (!target) return
    if (target.hidden) {
      const row = entries.find(r => r.el === target)
      if (!row) return
      if (!results.includes(row)) reset()
      pageOfResults(Math.floor(results.indexOf(row)/pageSize))
    }
    const panel = target.querySelector('details')
    if (panel) panel.open = true
    requestAnimationFrame(() => target.scrollIntoView({block:'start'}))
  }
  document.addEventListener('click', e => {
    const a = e.target.closest('a[href^="#case-"]')
    if (a) reveal(a.getAttribute('href'))
  })
  window.addEventListener('hashchange', () => reveal(location.hash))
  for (const pair of document.querySelectorAll('.compare')) {
    const A = pair.querySelector('select')
    const B = pair.querySelector('select:last-of-type')
    const out = pair.querySelector('output')
    const sources = Array.from(pair.closest('details').querySelectorAll('tbody tr'), tr => ({
      name:tr.cells[0].textContent, color:tr.querySelector('span').style.getPropertyValue('--color'),
      rect:tr.dataset.box.split(',').map(Number),
      y:Number(tr.dataset.y), yAtOnePixel:tr.dataset.bounds.split(',').map(Number)
    }))
    for (const [index,t] of sources.entries()) {
      A.add(new Option('① ' + t.name, String(index)))
      B.add(new Option('② ' + t.name, String(index)))
    }
    const [i,j] = pair.dataset.initial.split(',')
    A.value = i
    B.value = j
    const panel = pair.querySelector('.inspect')
    const [w,h] = panel.dataset.imageSize.split(',').map(Number)
    const board = panel.querySelector('.board')
    const notice = panel.querySelector('.notice')
    const show = panel.querySelector('.reveal')
    const toggle = panel.querySelector('.toggle')
    const markers = board.querySelector('.position')
    const place = (box,t) => {
      const [x,y,r,b] = t.rect
      Object.assign(box.style, {
        left:100*x/w+'%', top:100*y/h+'%', width:100*(r-x)/w+'%', height:100*(b-y)/h+'%'
      })
      box.title = t.name
    }
    const showMarkers = display => {
      markers.hidden = !display
      toggle.textContent = display ? '隐藏取样框' : '显示取样框'
      toggle.setAttribute('aria-pressed', String(display))
    }
    toggle.addEventListener('click', () => showMarkers(markers.hidden))
    // Load only on explicit request. Do not rescale coordinates onto a different raster.
    let active
    show.addEventListener('click', () => {
      if (active) {
        active.remove()
        active = null
        board.hidden = toggle.hidden = true
        notice.textContent = ''
        show.setAttribute('aria-expanded','false')
        show.textContent = '加载实拍并标出两处'
        return
      }
      const picture = new Image()
      active = picture
      picture.alt = pair.closest('article').dataset.observation
      picture.referrerPolicy = 'no-referrer'
      show.textContent = '收起实拍'
      show.setAttribute('aria-expanded','true')
      notice.textContent = '正在从来源网站读取这张照片…'
      const error = msg => {
        if (active !== picture) return
        active = null
        notice.textContent = msg
        show.textContent = '重新加载'
        show.setAttribute('aria-expanded','false')
      }
      picture.onerror = () => error('未能读取照片，可点上方“查看出处”核对图序。')
      picture.onload = () => {
        if (active !== picture) return
        if (picture.naturalWidth !== w || picture.naturalHeight !== h) {
          error('来源图尺寸已变，停用取样框。可点上方“查看出处”核对版本。')
          return
        }
        showMarkers(true)
        notice.textContent = '① 青框与 ② 黄框对应上面的选择。图源可能更新，读数以采集时为准。'
        board.style.maxWidth = w + 'px'
        board.prepend(picture)
        toggle.hidden = board.hidden = false
      }
      picture.src = pair.closest('article').querySelector('.source-links a').href
    })
    const update = () => {
      const a = sources[Number(A.value)], b = sources[Number(B.value)]
      pair.style.setProperty('--first',a.color)
      pair.style.setProperty('--second',b.color)
      place(markers.firstElementChild,a)
      place(markers.lastElementChild,b)
      markers.lastElementChild.hidden = a === b
      if (a === b) {
        out.textContent = '选两个不同的区域，比较同一张照片里的明暗。'
        return
      }
      const {gap,low,high,brighter} = luoyangGuide.compare(a,b)
      const signed = n => (n>0?'+':'') + n.toFixed(2).replace('-','−')
      const result = brighter ? '移框后仍是「'+ (brighter===1?a.name:b.name) +'」更亮。' :
        '移框后的范围重叠，还不能确定哪处更亮，请结合画面判断。'
      out.textContent = '前者减后者的 Y′ 差为 ' + signed(gap) + '，各移一像素时在 ' + signed(low) + ' 至 ' + signed(high) + ' 之间。' + result
    }
    pair.addEventListener('change',update)
    update()
    pair.hidden = false
  }
  filter()
  reveal(location.hash)
})()
