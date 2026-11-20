import { useEffect, useRef, useState } from 'react'

function useReveal<T extends HTMLElement>(threshold = 0.2) {
  const ref = useRef<T | null>(null)
  useEffect(() => {
    const node = ref.current
    if (!node) return
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-in')
          observer.unobserve(entry.target)
        }
      })
    }, { threshold, rootMargin: '0px 0px -6% 0px' })
    observer.observe(node)
    return () => observer.disconnect()
  }, [threshold])
  return ref
}

function Counter({ to, suffix = '', decimals = 0 }: { to: number; suffix?: string; decimals?: number }) {
  const ref = useRef<HTMLSpanElement | null>(null)
  const [value, setValue] = useState(0)

  useEffect(() => {
    const node = ref.current
    if (!node) return
    let frame = 0
    const observer = new IntersectionObserver((entries) => {
      if (!entries[0].isIntersecting) return
      observer.disconnect()
      const start = performance.now()
      const tick = (now: number) => {
        const t = Math.min(1, (now - start) / 1500)
        const eased = 1 - Math.pow(1 - t, 3)
        setValue(to * eased)
        if (t < 1) frame = requestAnimationFrame(tick)
      }
      frame = requestAnimationFrame(tick)
    }, { threshold: 0.5 })
    observer.observe(node)
    return () => { observer.disconnect(); cancelAnimationFrame(frame) }
  }, [to])

  const shown = decimals ? value.toFixed(decimals) : Math.round(value).toString()
  return <span ref={ref}>{shown}{suffix}</span>
}

const STORY = [
  {
    n: '01',
    label: 'Прибытие',
    title: 'Машина на КПП — сразу в системе',
    text: 'Прибытие и тип груза фиксируются событием. Диспетчеру не нужно звонить охране, чтобы узнать, кто приехал.',
    image: '/hero.png',
    alt: 'Экран обзора: 3D-площадка, очередь и статусы',
  },
  {
    n: '02',
    label: 'Решение',
    title: 'Док выбирается по факту, а не по памяти',
    text: 'Карточка машины показывает время ожидания, рейс и три группы ворот: подходят и свободны, подходят но заняты, не подходят с причиной.',
    image: '/screen-docks.png',
    alt: 'Карточка машины с выбором дока',
  },
  {
    n: '03',
    label: 'Результат',
    title: 'Цикл виден в цифрах',
    text: 'Ожидание, время у дока и время на территории считаются из событий. Метрики нельзя «нарисовать» — они складываются из фактов.',
    image: '/screen-analytics.png',
    alt: 'Экран аналитики с метриками',
  },
]

export function Landing() {
  const [story, setStory] = useState(0)
  const storyRef = useRef<HTMLDivElement | null>(null)
  const heroRef = useReveal<HTMLDivElement>()
  const statsRef = useReveal<HTMLDivElement>()
  const objectRef = useReveal<HTMLDivElement>()
  const rolesRef = useReveal<HTMLDivElement>()

  useEffect(() => {
    const onScroll = () => {
      const node = storyRef.current
      if (!node) return
      const rect = node.getBoundingClientRect()
      const total = rect.height - window.innerHeight
      const passed = Math.min(1, Math.max(0, -rect.top / Math.max(total, 1)))
      setStory(Math.min(STORY.length - 1, Math.floor(passed * STORY.length)))
    }
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  return (
    <div className="wr">
      <header className="wr-nav">
        <a className="wr-brand" href="/">
          <span className="wr-mark">W</span>
          WareTwin
        </a>
        <nav className="wr-links">
          <a href="#product">Продукт</a>
          <a href="#object">Объект</a>
          <a href="#roles">Доступ</a>
        </nav>
        <div className="wr-nav-actions">
          <a className="wr-ghost" href="/login">Войти</a>
          <a className="wr-btn" href="/login">Демо</a>
        </div>
      </header>

      <main>
        <section className="wr-hero">
          <div className="wr-wrap">
            <div className="wr-hero-grid">
              <div ref={heroRef} className="wr-hero-copy wr-reveal">
                <div className="wr-eyebrow">Цифровой двойник склада</div>
                <h1>
                  Склад,<br />
                  который<br />
                  <span>видно</span>
                </h1>
              </div>

              <div className="wr-hero-side">
                <p className="wr-hero-lead">
                  Очередь на КПП, занятость ворот, погрузка и выезд — одна живая
                  картина. Проблема видна до того, как стала простоем.
                </p>
                <div className="wr-hero-actions">
                  <a className="wr-btn wr-btn-lg" href="/login">Открыть демо</a>
                  <a className="wr-link" href="#product">Смотреть продукт →</a>
                </div>
                <dl className="wr-hero-facts">
                  <div><dt>3</dt><dd>площадки в системе</dd></div>
                  <div><dt>6</dt><dd>ворот на каждой</dd></div>
                  <div><dt>24/7</dt><dd>картина без обзвона</dd></div>
                </dl>
              </div>
            </div>

            <figure className="wr-hero-shot">
              <img src="/hero.png" alt="Интерфейс WareTwin: 3D-площадка и панели" />
            </figure>
          </div>
        </section>

        <section className="wr-numbers">
          <div className="wr-wrap">
            <div ref={statsRef} className="wr-numbers-grid wr-reveal">
              <div className="wr-number">
                <b><Counter to={6} /></b>
                <span>ворот на площадке — столько же доков в модели</span>
              </div>
              <div className="wr-number">
                <b><Counter to={2} suffix="–3" /><i> мин</i></b>
                <span>реакция на проблему вместо 15–40 минут обзвона</span>
              </div>
              <div className="wr-number">
                <b><Counter to={0.861} decimals={3} /></b>
                <span>mAP детектора на синтетических кадрах</span>
              </div>
            </div>
          </div>
        </section>

        <section className="wr-story" id="product" ref={storyRef}>
          <div className="wr-story-inner">
            <div className="wr-story-copy">
              <div className="wr-eyebrow">Как это работает</div>
              <h2>Три шага от КПП до цифры</h2>

              <ol className="wr-story-steps">
                {STORY.map((step, index) => (
                  <li key={step.n} className={index === story ? 'active' : ''}>
                    <span className="wr-step-n">{step.n}</span>
                    <div>
                      <em>{step.label}</em>
                      <h3>{step.title}</h3>
                      <p>{step.text}</p>
                    </div>
                  </li>
                ))}
              </ol>
            </div>

            <div className="wr-story-stage">
              {STORY.map((step, index) => (
                <figure key={step.n} className={index === story ? 'on' : ''}>
                  <img src={step.image} alt={step.alt} loading={index === 0 ? 'eager' : 'lazy'} />
                </figure>
              ))}
              <div className="wr-stage-progress">
                {STORY.map((step, index) => (
                  <i key={step.n} className={index <= story ? 'on' : ''} />
                ))}
              </div>
            </div>
          </div>
        </section>

        <section className="wr-object" id="object">
          <div className="wr-wrap">
            <div ref={objectRef} className="wr-object-head wr-reveal">
              <div className="wr-eyebrow">Объект</div>
              <h2>Модель собрана с реальной площадки</h2>
              <p>
                Шесть ворот с док-шелтерами, паллетные стеллажи, двор и зона
                ожидания. Не абстрактная схема — узнаваемое место.
              </p>
            </div>

            <div className="wr-object-grid">
              <figure className="wr-photo">
                <img src="/photos/facade.jpg" alt="Фасад склада с шестью воротами" loading="lazy" />
                <figcaption><b>Фасад</b><span>шесть ворот — столько же доков в модели</span></figcaption>
              </figure>
              <figure className="wr-photo">
                <img src="/photos/racking.jpg" alt="Стеллажи склада внутри" loading="lazy" />
                <figcaption><b>Внутри</b><span>паллетное хранение, оранжевые балки</span></figcaption>
              </figure>
              <figure className="wr-photo wr-photo-wide">
                <img src="/photos/scene-iso.jpg" alt="3D-модель площадки" loading="lazy" />
                <figcaption><b>3D-модель</b><span>состояние приходит из системы, а не рисуется</span></figcaption>
              </figure>
            </div>
          </div>
        </section>

        <section className="wr-roles" id="roles">
          <div className="wr-wrap">
            <div ref={rolesRef} className="wr-reveal">
              <div className="wr-eyebrow">Доступ</div>
              <h2>Три роли. Права проверяет сервер.</h2>
              <div className="wr-role-grid">
                <article>
                  <h3>Диспетчер</h3>
                  <p>Очередь, назначение доков, подтверждение приёмки.</p>
                </article>
                <article>
                  <h3>Администратор</h3>
                  <p>Пользователи, роли и демонстрационный сценарий.</p>
                </article>
                <article>
                  <h3>Наблюдатель</h3>
                  <p>Смотрит площадку и журнал без права менять состояние.</p>
                </article>
              </div>
            </div>
          </div>
        </section>

        <section className="wr-final">
          <div className="wr-wrap">
            <h2>Посмотреть<br />вживую</h2>
            <p>Демо-стенд открывается в браузере: очередь, назначение дока, погрузка и выезд.</p>
            <a className="wr-btn wr-btn-lg" href="/login">Открыть демо</a>
            <span className="wr-note">Учебная модель · данные синтетические</span>
          </div>
        </section>
      </main>

      <footer className="wr-footer">
        <div className="wr-wrap">
          <a className="wr-brand" href="/"><span className="wr-mark">W</span>WareTwin</a>
          <span>Цифровой двойник склада · учебный проект</span>
          <nav>
            <a href="/login">Вход</a>
            <a href="#object">Объект</a>
            <a href="#roles">Доступ</a>
          </nav>
        </div>
      </footer>
    </div>
  )
}
